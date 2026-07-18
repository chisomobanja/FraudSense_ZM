from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.technique import FraudTactic, FraudTechnique, FraudTechniqueDetection, TechniqueStatus
from app.models.alert import Alert

router = APIRouter(prefix="/research", tags=["research"])


@router.get("/matrix")
async def get_fraud_matrix(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FraudTactic).order_by(FraudTactic.order)
    )
    tactics = result.scalars().all()

    matrix = []
    for tactic in tactics:
        techniques_res = await db.execute(
            select(FraudTechnique).where(FraudTechnique.tactic_id == tactic.id)
        )
        techniques = techniques_res.scalars().all()

        technique_list = []
        for t in techniques:
            detection_res = await db.execute(
                select(FraudTechniqueDetection).where(FraudTechniqueDetection.technique_id == t.id)
            )
            detections = detection_res.scalars().all()

            alert_count_res = await db.execute(
                select(func.count(Alert.id)).where(Alert.technique_id == t.id)
            )
            alert_count = alert_count_res.scalar() or 0

            technique_list.append({
                "id": t.technique_id,
                "name": t.name,
                "description": t.description,
                "status": t.status.value,
                "alert_count": alert_count,
                "detection_methods": t.detection_methods or [],
                "indicators": t.indicators or [],
                "detections": [
                    {
                        "engine": d.engine_name,
                        "rule": d.rule_name,
                        "score": d.score,
                    }
                    for d in detections
                ],
            })

        matrix.append({
            "id": tactic.tactic_id,
            "name": tactic.name,
            "description": tactic.description,
            "techniques": technique_list,
        })

    return {"tactics": matrix}


@router.get("/techniques/{technique_id}")
async def get_technique_detail(technique_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FraudTechnique).where(FraudTechnique.technique_id == technique_id)
    )
    technique = result.scalar_one_or_none()
    if not technique:
        raise HTTPException(status_code=404, detail="Technique not found")

    tactic_res = await db.execute(
        select(FraudTactic).where(FraudTactic.id == technique.tactic_id)
    )
    tactic = tactic_res.scalar_one()

    detection_res = await db.execute(
        select(FraudTechniqueDetection).where(FraudTechniqueDetection.technique_id == technique.id)
    )
    detections = detection_res.scalars().all()

    alert_count_res = await db.execute(
        select(func.count(Alert.id)).where(Alert.technique_id == technique.id)
    )
    alert_count = alert_count_res.scalar() or 0

    recent_alerts_res = await db.execute(
        select(Alert)
        .where(Alert.technique_id == technique.id)
        .order_by(Alert.created_at.desc())
        .limit(10)
    )
    recent_alerts = recent_alerts_res.scalars().all()

    return {
        "id": technique.technique_id,
        "name": technique.name,
        "description": technique.description,
        "status": technique.status.value,
        "tactic": {
            "id": tactic.tactic_id,
            "name": tactic.name,
        },
        "detection_methods": technique.detection_methods or [],
        "indicators": technique.indicators or [],
        "mitigations": technique.mitigations or [],
        "data_sources": technique.data_sources or [],
        "detections": [
            {
                "engine": d.engine_name,
                "rule": d.rule_name,
                "score": d.score,
            }
            for d in detections
        ],
        "alert_count": alert_count,
        "recent_alerts": [
            {
                "id": a.id,
                "title": a.title,
                "fraud_score": a.fraud_score,
                "status": a.status.value,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_alerts
        ],
    }


@router.get("/tactics")
async def get_tactics(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FraudTactic).order_by(FraudTactic.order)
    )
    tactics = result.scalars().all()

    output = []
    for tactic in tactics:
        tech_count_res = await db.execute(
            select(func.count(FraudTechnique.id)).where(FraudTechnique.tactic_id == tactic.id)
        )
        total = tech_count_res.scalar() or 0

        active_res = await db.execute(
            select(func.count(FraudTechnique.id)).where(
                FraudTechnique.tactic_id == tactic.id,
                FraudTechnique.status == TechniqueStatus.ACTIVE,
            )
        )
        active = active_res.scalar() or 0

        gap_res = await db.execute(
            select(func.count(FraudTechnique.id)).where(
                FraudTechnique.tactic_id == tactic.id,
                FraudTechnique.status == TechniqueStatus.GAP,
            )
        )
        gaps = gap_res.scalar() or 0

        alert_res = await db.execute(
            select(func.count(Alert.id))
            .select_from(Alert)
            .join(FraudTechnique, Alert.technique_id == FraudTechnique.id)
            .where(FraudTechnique.tactic_id == tactic.id)
        )
        alerts = alert_res.scalar() or 0

        output.append({
            "id": tactic.tactic_id,
            "name": tactic.name,
            "description": tactic.description,
            "technique_count": total,
            "active_count": active,
            "gap_count": gaps,
            "alert_count": alerts,
        })

    return {"tactics": output}
