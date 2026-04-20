type MessageHandler = (data: unknown) => void;

class WebSocketService {
  private ws: WebSocket | null = null;
  private handlers: Set<MessageHandler> = new Set();
  private reconnectTimeout: number | null = null;
  private shouldReconnect = true;

  connect(room = "global") {
    this.shouldReconnect = true;
    const wsUrl = import.meta.env.VITE_WS_URL || `ws://${window.location.host}`;
    const url = `${wsUrl}/ws/transactions/live?room=${room}`;

    try {
      this.ws = new WebSocket(url);

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          this.handlers.forEach((h) => h(data));
        } catch {}
      };

      this.ws.onclose = () => {
        if (this.shouldReconnect) {
          this.reconnectTimeout = window.setTimeout(() => this.connect(room), 3000);
        }
      };

      this.ws.onerror = () => {
        this.ws?.close();
      };

      const pingInterval = setInterval(() => {
        if (this.ws?.readyState === WebSocket.OPEN) {
          this.ws.send("ping");
        } else {
          clearInterval(pingInterval);
        }
      }, 30000);
    } catch {
      // silently fail if WS unavailable
    }
  }

  disconnect() {
    this.shouldReconnect = false;
    if (this.reconnectTimeout) clearTimeout(this.reconnectTimeout);
    this.ws?.close();
    this.ws = null;
  }

  subscribe(handler: MessageHandler) {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  get isConnected() {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}

export const wsService = new WebSocketService();
