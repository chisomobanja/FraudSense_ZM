"""
BaseAgent — abstract class for building FraudSense agents.

An agent is an independent process that connects to the Fraud Manager (boss),
registers itself, receives tasks, executes detection logic, and reports results.

Usage:
    class MyAgent(BaseAgent):
        async def execute_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
            # do detection work
            return {"score": 0.85, "reasons": ["suspicious pattern"]}

    agent = MyAgent(name="vel-agent-1", agent_type="velocity", manager_url="http://localhost:8001")
    await agent.run()
"""

import asyncio
import os
import platform
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
import structlog

from app.agent.models import AgentType, TaskStatus

logger = structlog.get_logger()


class BaseAgent(ABC):
    """
    Abstract base for all FraudSense agents.

    Handles:
      - Registration with the Fraud Manager
      - Periodic heartbeats
      - Task polling & execution
      - Result submission
    """

    HEARTBEAT_INTERVAL_SECONDS = 30
    POLL_INTERVAL_SECONDS = 5
    MAX_RETRIES = 3

    def __init__(
        self,
        name: str,
        agent_type: AgentType,
        manager_url: str = "http://localhost:8001",
        version: str = "1.0.0",
        capabilities: Optional[List[str]] = None,
        config: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
    ):
        self.name = name
        self.agent_type = agent_type
        self.manager_url = manager_url.rstrip("/")
        self.version = version
        self.capabilities = capabilities or []
        self.config = config or {}
        self.api_key = api_key
        self.agent_id: Optional[str] = None
        self._running = False
        self._tasks_processed = 0
        self._http = httpx.AsyncClient(timeout=30.0)
        self._hostname = platform.node()
        self._ip = self._get_ip()

    def _get_ip(self) -> str:
        try:
            import socket
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "0.0.0.0"

    @property
    def api_base(self) -> str:
        return f"{self.manager_url}/api/v1/agents"

    async def register(self) -> bool:
        payload = {
            "name": self.name,
            "agent_type": self.agent_type.value if isinstance(self.agent_type, AgentType) else self.agent_type,
            "version": self.version,
            "ip_address": self._ip,
            "hostname": self._hostname,
            "capabilities": self.capabilities,
            "config": self.config,
        }
        for attempt in range(self.MAX_RETRIES):
            try:
                resp = await self._http.post(f"{self.api_base}/register", json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    self.agent_id = data["agent_id"]
                    self.api_key = data.get("api_key", self.api_key)
                    logger.info("agent_registered", agent_id=self.agent_id, name=self.name)
                    return True
                logger.warning("agent_register_failed", status=resp.status_code, body=resp.text)
            except Exception as e:
                logger.error("agent_register_error", error=str(e))
            await asyncio.sleep(2 ** attempt)
        return False

    async def send_heartbeat(self) -> bool:
        if not self.agent_id:
            return False
        payload = {
            "agent_id": self.agent_id,
            "cpu_usage": self._get_cpu_usage(),
            "memory_usage": self._get_memory_usage(),
            "tasks_queued": 0,
            "tasks_processed": self._tasks_processed,
            "status_message": "running",
        }
        try:
            resp = await self._http.post(f"{self.api_base}/heartbeat", json=payload)
            if resp.status_code == 200:
                return True
        except Exception as e:
            logger.error("heartbeat_failed", error=str(e))
        return False

    async def poll_and_execute(self) -> None:
        if not self.agent_id:
            return

        try:
            resp = await self._http.get(f"{self.api_base}/{self.agent_id}/tasks")
            if resp.status_code != 200:
                return
            tasks = resp.json().get("tasks", [])
        except Exception as e:
            logger.error("poll_failed", error=str(e))
            return

        for task_data in tasks:
            task_id = task_data.get("id")
            if not task_id:
                continue

            # Claim the task
            try:
                claim_resp = await self._http.post(f"{self.api_base}/{self.agent_id}/claim", json={"task_id": task_id})
                if claim_resp.status_code != 200:
                    continue
            except Exception:
                continue

            # Execute
            start = datetime.utcnow()
            try:
                result = await self.execute_task(task_data.get("payload", {}))
                processing_ms = (datetime.utcnow() - start).total_seconds() * 1000
                await self.submit_result(task_id, TaskStatus.COMPLETED, result=result, processing_time_ms=processing_ms)
                self._tasks_processed += 1
            except Exception as e:
                processing_ms = (datetime.utcnow() - start).total_seconds() * 1000
                await self.submit_result(task_id, TaskStatus.FAILED, error_message=str(e), processing_time_ms=processing_ms)

    async def submit_result(
        self, task_id: str, status: TaskStatus,
        result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
        processing_time_ms: Optional[float] = None,
    ) -> bool:
        if not self.agent_id:
            return False
        payload = {
            "agent_id": self.agent_id,
            "task_id": task_id,
            "status": status.value,
            "result": result,
            "error_message": error_message,
            "processing_time_ms": processing_time_ms,
        }
        try:
            resp = await self._http.post(f"{self.api_base}/result", json=payload)
            return resp.status_code == 200
        except Exception as e:
            logger.error("result_submit_failed", error=str(e))
            return False

    @abstractmethod
    async def execute_task(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def _get_cpu_usage(self) -> Optional[float]:
        try:
            import psutil
            return psutil.cpu_percent(interval=0.1)
        except ImportError:
            return None

    def _get_memory_usage(self) -> Optional[float]:
        try:
            import psutil
            return psutil.virtual_memory().percent
        except ImportError:
            return None

    async def run(self) -> None:
        self._running = True
        registered = await self.register()
        if not registered:
            logger.error("agent_failed_to_register", name=self.name)
            return

        logger.info("agent_started", name=self.name, agent_id=self.agent_id, type=self.agent_type.value)

        async def heartbeat_loop():
            while self._running:
                await self.send_heartbeat()
                await asyncio.sleep(self.HEARTBEAT_INTERVAL_SECONDS)

        async def poll_loop():
            while self._running:
                await self.poll_and_execute()
                await asyncio.sleep(self.POLL_INTERVAL_SECONDS)

        try:
            await asyncio.gather(heartbeat_loop(), poll_loop())
        except asyncio.CancelledError:
            pass
        finally:
            self._running = False
            await self._http.aclose()
            logger.info("agent_stopped", name=self.name, agent_id=self.agent_id)

    async def stop(self) -> None:
        self._running = False
