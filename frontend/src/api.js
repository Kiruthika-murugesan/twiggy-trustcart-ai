const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export async function apiRequest(path, { token, ...options } = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const raw = await response.text();
  let data;
  try {
    data = raw ? JSON.parse(raw) : {};
  } catch {
    data = { detail: raw || 'Unexpected server response.' };
  }

  if (!response.ok) {
    const message = typeof data.detail === 'string'
      ? data.detail
      : (data.detail?.message || (Array.isArray(data.detail?.violations) ? data.detail.violations.join('; ') : `Request failed (${response.status}).`));
    throw new Error(message);
  }
  return data;
}

// Fetch-based SSE sends the bearer header; EventSource cannot set that header.
// Never retry a chat mutation automatically after a disconnect.
export async function streamRequest(path, {token, signal, body, method="GET", onEvent}) {
  const response = await fetch(API_BASE+path, {method, signal, body:body===undefined?undefined:JSON.stringify(body),
    headers:{Authorization:"Bearer "+token,"Content-Type":"application/json",Accept:"text/event-stream"}});
  if (!response.ok || !response.body || !response.headers.get("content-type")?.includes("text/event-stream")) {
    throw new Error("Live connection failed ("+response.status+"). Check cart and orders before retrying.");
  }
  const reader=response.body.getReader(), decoder=new TextDecoder();
  let buffer="";
  try {
    while (true) {
      const {value,done}=await reader.read();
      buffer+=decoder.decode(value,{stream:!done});
      let split;
      while((split=buffer.indexOf("\n\n"))!==-1) {
        const frame=buffer.slice(0,split); buffer=buffer.slice(split+2);
        const data=frame.split("\n").filter(line=>line.startsWith("data: ")).map(line=>line.slice(6)).join("\n");
        if(data) onEvent(JSON.parse(data));
      }
      if(done) break;
    }
  } finally { reader.releaseLock(); }
}
