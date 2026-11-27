import { transcriptionSocketUrl } from '../../lib/config';

/** One transcription socket. The access token is not placed in the URL. */

export type ServerEvent = {
  type: string;
  adapter?: string;
  status?: string;
  turnId?: string;
  text?: string;
  segmentId?: string;
  seq?: number;
  startMs?: number;
  endMs?: number;
  language?: string;
  lastSeq?: number;
  code?: string;
  message?: string;
  recoverable?: boolean;
  reason?: string;
  limits?: { vadSilenceMs: number; maxUtteranceMs: number };
};

export type LiveSocket = {
  sendJson: (body: object) => void;
  sendAudio: (seq: number, pcm: ArrayBuffer) => void;
  close: () => void;
};

/** Open the socket for a one-time ticket and report each server message. */
export function openLiveSocket(
  ticket: string,
  onEvent: (event: ServerEvent) => void,
  onDrop: () => void,
): Promise<LiveSocket> {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(
      `${transcriptionSocketUrl()}?ticket=${encodeURIComponent(ticket)}`,
    );
    socket.binaryType = 'arraybuffer';
    const api: LiveSocket = {
      sendJson: (body) => {
        if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(body));
      },
      sendAudio: (seq, pcm) => {
        if (socket.readyState !== WebSocket.OPEN) return;
        const packet = new Uint8Array(4 + pcm.byteLength);
        new DataView(packet.buffer).setUint32(0, seq);
        packet.set(new Uint8Array(pcm), 4);
        socket.send(packet);
      },
      close: () => socket.close(),
    };
    socket.onopen = () => resolve(api);
    socket.onerror = () => reject(new Error('Could not open the recording connection.'));
    socket.onmessage = (message) => {
      if (typeof message.data !== 'string') return;
      onEvent(JSON.parse(message.data) as ServerEvent);
    };
    socket.onclose = () => onDrop();
  });
}
