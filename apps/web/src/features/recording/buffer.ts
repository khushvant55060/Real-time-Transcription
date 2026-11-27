/** Unacknowledged microphone frames, so a reconnect can replay them. */

const DB_NAME = 'vaaniflow-audio';
const STORE = 'frames';

export type StoredFrame = { key: string; sessionId: string; seq: number; pcm: ArrayBuffer };

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE)) {
        db.createObjectStore(STORE, { keyPath: 'key' });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** Keep one frame until the server acks its sequence. */
export async function saveFrame(sessionId: string, seq: number, pcm: ArrayBuffer): Promise<void> {
  const db = await openDb();
  await transaction(db, 'readwrite', (store) => {
    store.put({ key: `${sessionId}:${seq}`, sessionId, seq, pcm });
  });
  db.close();
}

/** Frames still waiting for an ack, in order. */
export async function framesAfter(sessionId: string, lastSeq: number): Promise<StoredFrame[]> {
  const db = await openDb();
  const rows = await requestResult<StoredFrame[]>(db, 'readonly', (store) => store.getAll());
  db.close();
  return rows
    .filter((row) => row.sessionId === sessionId && row.seq > lastSeq)
    .sort((left, right) => left.seq - right.seq);
}

/** Drop frames the server has acknowledged. */
export async function dropThrough(sessionId: string, lastSeq: number): Promise<void> {
  const pending = await framesAfter(sessionId, 0);
  const db = await openDb();
  await transaction(db, 'readwrite', (store) => {
    pending.filter((row) => row.seq <= lastSeq).forEach((row) => store.delete(row.key));
  });
  db.close();
}

function transaction(
  db: IDBDatabase,
  mode: IDBTransactionMode,
  run: (store: IDBObjectStore) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, mode);
    run(tx.objectStore(STORE));
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

function requestResult<T>(
  db: IDBDatabase,
  mode: IDBTransactionMode,
  run: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, mode);
    const request = run(tx.objectStore(STORE));
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}
