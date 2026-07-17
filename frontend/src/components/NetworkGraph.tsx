import { useEffect, useRef, useState, useCallback } from "react";

interface GraphNode {
  id: string;
  label?: string;
  type?: string;
  risk_score?: number;
  is_center?: boolean;
  degree?: number;
}

interface GraphEdge {
  source: string;
  target: string;
  relationship?: string;
  weight?: number;
  count?: number;
}

interface NetworkGraphProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  width?: number;
  height?: number;
}

const TYPE_COLORS: Record<string, string> = {
  person: "#1565C0",
  phone_number: "#E8192C",
  account: "#FFB300",
  device: "#9C27B0",
  website: "#00CC6A",
  location: "#FF5722",
  social_media: "#E91E63",
  email: "#00BCD4",
  crypto_wallet: "#4CAF50",
  ip_address: "#607D8B",
  organization: "#795548",
  merchant: "#FDD835",
  transaction: "#90A4AE",
  unknown: "#666666",
};

const TYPE_LABELS: Record<string, string> = {
  person: "Person",
  phone_number: "Phone",
  account: "Account",
  device: "Device",
  website: "Website",
  location: "Location",
  social_media: "Social",
  email: "Email",
  crypto_wallet: "Crypto",
  ip_address: "IP",
  organization: "Org",
  merchant: "Merchant",
  transaction: "Tx",
};

interface Position {
  x: number;
  y: number;
}

export function NetworkGraph({ nodes, edges, width, height }: NetworkGraphProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [dimensions, setDimensions] = useState({ width: width || 500, height: height || 400 });
  const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const animFrameRef = useRef<number>(0);
  const positionsRef = useRef<Map<string, Position>>(new Map());
  const velocitiesRef = useRef<Map<string, { vx: number; vy: number }>>(new Map());
  const dragRef = useRef<{ nodeId: string | null; offsetX: number; offsetY: number }>({
    nodeId: null, offsetX: 0, offsetY: 0,
  });

  const initializeLayout = useCallback(() => {
    const pos = new Map<string, Position>();
    const vel = new Map<string, { vx: number; vy: number }>();
    const centerX = dimensions.width / 2;
    const centerY = dimensions.height / 2;

    nodes.forEach((node, i) => {
      const angle = (2 * Math.PI * i) / nodes.length;
      const radius = Math.min(dimensions.width, dimensions.height) * 0.3;
      pos.set(node.id, {
        x: centerX + radius * Math.cos(angle) + (Math.random() - 0.5) * 50,
        y: centerY + radius * Math.sin(angle) + (Math.random() - 0.5) * 50,
      });
      vel.set(node.id, { vx: 0, vy: 0 });
    });

    if (nodes.length > 0 && !pos.has(nodes[0].id)) {
      nodes.forEach((node, i) => {
        pos.set(node.id, {
          x: centerX + (Math.random() - 0.5) * dimensions.width * 0.5,
          y: centerY + (Math.random() - 0.5) * dimensions.height * 0.5,
        });
        vel.set(node.id, { vx: 0, vy: 0 });
      });
    }

    positionsRef.current = pos;
    velocitiesRef.current = vel;
  }, [nodes, dimensions]);

  useEffect(() => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    if (!width || !height) {
      setDimensions({ width: rect.width || 500, height: rect.height || 400 });
    }
  }, [width, height, containerRef.current]);

  useEffect(() => {
    initializeLayout();

    const REPULSION = 5000;
    const ATTRACTION = 0.005;
    const DAMPING = 0.85;
    const CENTER_GRAVITY = 0.01;
    const MIN_VELOCITY = 0.1;
    const ITERATIONS = 100;

    let iteration = 0;
    let isStable = false;

    function simulate() {
      if (isStable || iteration >= ITERATIONS) {
        draw();
        return;
      }

      const pos = positionsRef.current;
      const vel = velocitiesRef.current;

      positionsRef.current.forEach((p, id) => {
        let fx = 0, fy = 0;

        pos.forEach((other, otherId) => {
          if (id === otherId) return;
          const dx = p.x - other.x;
          const dy = p.y - other.y;
          const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
          const force = REPULSION / (dist * dist);
          fx += (dx / dist) * force;
          fy += (dy / dist) * force;
        });

        const isCenter = nodes.find((n) => n.id === id)?.is_center;
        const cx = dimensions.width / 2;
        const cy = dimensions.height / 2;
        fx += (cx - p.x) * CENTER_GRAVITY * (isCenter ? 2 : 1);
        fy += (cy - p.y) * CENTER_GRAVITY * (isCenter ? 2 : 1);

        edges.forEach((edge) => {
          if (edge.source === id) {
            const target = pos.get(edge.target);
            if (target) {
              const dx = target.x - p.x;
              const dy = target.y - p.y;
              const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
              fx += dx * ATTRACTION * (isCenter ? 0.3 : 1);
              fy += dy * ATTRACTION * (isCenter ? 0.3 : 1);
            }
          }
          if (edge.target === id) {
            const source = pos.get(edge.source);
            if (source) {
              const dx = source.x - p.x;
              const dy = source.y - p.y;
              const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
              fx += dx * ATTRACTION * 1.2;
              fy += dy * ATTRACTION * 1.2;
            }
          }
        });

        const v = vel.get(id);
        if (v) {
          v.vx = (v.vx + fx * 0.1) * DAMPING;
          v.vy = (v.vy + fy * 0.1) * DAMPING;
          p.x += v.vx;
          p.y += v.vy;
          p.x = Math.max(20, Math.min(dimensions.width - 20, p.x));
          p.y = Math.max(20, Math.min(dimensions.height - 20, p.y));
        }
      });

      iteration++;
      isStable = Array.from(vel.values()).every(
        (v) => Math.abs(v.vx) < MIN_VELOCITY && Math.abs(v.vy) < MIN_VELOCITY
      );

      draw();
      animFrameRef.current = requestAnimationFrame(simulate);
    }

    animFrameRef.current = requestAnimationFrame(simulate);
    return () => cancelAnimationFrame(animFrameRef.current);
  }, [nodes, edges, dimensions]);

  function getNodeRadius(node: GraphNode): number {
    if (node.is_center) return 14;
    const degree = node.degree || 0;
    if (degree > 20) return 10;
    if (degree > 5) return 8;
    return 6;
  }

  function draw() {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    canvas.width = dimensions.width * dpr;
    canvas.height = dimensions.height * dpr;
    ctx.scale(dpr, dpr);

    ctx.clearRect(0, 0, dimensions.width, dimensions.height);

    ctx.fillStyle = "#0A0A0A";
    ctx.fillRect(0, 0, dimensions.width, dimensions.height);

    const nodeMap = new Map(nodes.map((n) => [n.id, n]));

    edges.forEach((edge) => {
      const source = positionsRef.current.get(edge.source);
      const target = positionsRef.current.get(edge.target);
      if (!source || !target) return;

      const sourceNode = nodeMap.get(edge.source);
      const targetNode = nodeMap.get(edge.target);
      const isSelected =
        selectedNode === edge.source || selectedNode === edge.target;

      ctx.beginPath();
      ctx.moveTo(source.x, source.y);
      ctx.lineTo(target.x, target.y);

      const baseAlpha = isSelected ? 0.8 : 0.15;
      const weight = edge.weight || 1;
      const lineWidth = Math.min(Math.max(weight / 5000, 0.5), 4);

      ctx.strokeStyle = `rgba(255, 255, 255, ${baseAlpha})`;
      ctx.lineWidth = lineWidth;
      ctx.stroke();

      if (edge.relationship) {
        const midX = (source.x + target.x) / 2;
        const midY = (source.y + target.y) / 2;
        ctx.fillStyle = `rgba(255, 255, 255, ${isSelected ? 0.7 : 0.2})`;
        ctx.font = "8px monospace";
        ctx.textAlign = "center";
        ctx.fillText(edge.relationship, midX, midY - 4);
      }
    });

    nodes.forEach((node) => {
      const pos = positionsRef.current.get(node.id);
      if (!pos) return;

      const radius = getNodeRadius(node);
      const color = TYPE_COLORS[node.type || "unknown"] || TYPE_COLORS.unknown;
      const isSelected = selectedNode === node.id;

      ctx.beginPath();
      ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);

      if (node.is_center) {
        ctx.fillStyle = color;
        ctx.fill();
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(pos.x, pos.y, radius + 4, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(255, 255, 255, 0.3)`;
        ctx.lineWidth = 1;
        ctx.setLineDash([3, 3]);
        ctx.stroke();
        ctx.setLineDash([]);
      } else if (isSelected) {
        ctx.fillStyle = color;
        ctx.fill();
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 2;
        ctx.stroke();
      } else if (node.risk_score && node.risk_score > 0.7) {
        ctx.fillStyle = color;
        ctx.fill();
        ctx.strokeStyle = "#E8192C";
        ctx.lineWidth = 1.5;
        ctx.stroke();
      } else {
        ctx.fillStyle = color;
        ctx.globalAlpha = 0.8;
        ctx.fill();
        ctx.globalAlpha = 1;
      }
    });

    nodes.forEach((node) => {
      const pos = positionsRef.current.get(node.id);
      if (!pos) return;

      if (node.is_center) {
        ctx.fillStyle = "#FFFFFF";
        ctx.font = "bold 10px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(node.label || node.id.slice(0, 8), pos.x, pos.y - 20);
      }
    });
  }

  function handleCanvasClick(e: React.MouseEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    let found: string | null = null;
    positionsRef.current.forEach((pos, id) => {
      const node = nodes.find((n) => n.id === id);
      if (!node) return;
      const radius = getNodeRadius(node);
      const dx = x - pos.x;
      const dy = y - pos.y;
      if (dx * dx + dy * dy < radius * radius) {
        found = id;
      }
    });

    setSelectedNode(found);
    if (found) {
      const node = nodes.find((n) => n.id === found);
      if (node) {
        setHoveredNode(node);
        setTooltipPos({ x: e.clientX - rect.left + 15, y: e.clientY - rect.top - 10 });
      }
    }
  }

  function handleCanvasMouseMove(e: React.MouseEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    let found: GraphNode | null = null;
    positionsRef.current.forEach((pos, id) => {
      const node = nodes.find((n) => n.id === id);
      if (!node) return;
      const radius = getNodeRadius(node);
      const dx = x - pos.x;
      const dy = y - pos.y;
      if (dx * dx + dy * dy < radius * radius) {
        found = node;
      }
    });

    if (found) {
      setHoveredNode(found);
      setTooltipPos({ x: e.clientX - rect.left + 15, y: e.clientY - rect.top - 10 });
      canvas.style.cursor = "pointer";
    } else {
      setHoveredNode(null);
      canvas.style.cursor = "default";
    }
  }

  return (
    <div ref={containerRef} style={{ width: "100%", height: "100%", position: "relative" }}>
      <canvas
        ref={canvasRef}
        width={dimensions.width}
        height={dimensions.height}
        onClick={handleCanvasClick}
        onMouseMove={handleCanvasMouseMove}
        style={{ width: dimensions.width, height: dimensions.height, display: "block" }}
      />

      {hoveredNode && (
        <div
          style={{
            position: "absolute",
            left: tooltipPos.x,
            top: tooltipPos.y,
            background: "#161616",
            border: "1px solid #333",
            padding: "8px 12px",
            fontSize: "11px",
            color: "#CCC",
            pointerEvents: "none",
            zIndex: 100,
            maxWidth: 220,
          }}
        >
          <p style={{ fontWeight: 700, color: "#FFF", marginBottom: 4, fontSize: 12 }}>
            {hoveredNode.label || hoveredNode.id.slice(0, 16)}
          </p>
          <p>Type: {TYPE_LABELS[hoveredNode.type || "unknown"] || hoveredNode.type}</p>
          {hoveredNode.risk_score !== undefined && (
            <p>Risk: {(hoveredNode.risk_score * 100).toFixed(0)}%</p>
          )}
          {hoveredNode.degree !== undefined && <p>Connections: {hoveredNode.degree}</p>}
        </div>
      )}

      {nodes.length === 0 && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#555",
            fontSize: 13,
          }}
        >
          No network data to visualize
        </div>
      )}
    </div>
  );
}
