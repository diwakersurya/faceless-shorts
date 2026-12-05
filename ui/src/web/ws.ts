// Live WebSocket link to the server: pushes render progress, logs, queue, library, models, and settings updates.
import type { Job, ModelTask, MyModels, QueuedJob, WatcherStatus } from "./api";
import { handleJobSnapshot, queryClient } from "./queries";
import { toast } from "./toast";

type ServerEvent =
  | { type: "job"; job: Job | null; queue: QueuedJob[] }
  | { type: "model_task"; task: ModelTask | null }
  | { type: "videos" }
  | { type: "models"; data: MyModels }
  | { type: "storyboards" }
  | { type: "project_assets"; projectName: string }
  | { type: "watcher"; status: WatcherStatus }
  | { type: "options" };

let socket: WebSocket | null = null;
let connected = false;
let retryDelay = 1000;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

export const isSocketConnected = () => connected;

export function connectSocket() {
  if (typeof window === "undefined" || socket) return;
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${window.location.host}/api/ws`);
  socket = ws;

  ws.addEventListener("open", () => {
    connected = true;
    retryDelay = 1000;
  });

  ws.addEventListener("message", (event) => {
    let msg: ServerEvent;
    try {
      msg = JSON.parse(String(event.data)) as ServerEvent;
    } catch {
      return;
    }
    if (msg.type === "job") {
      handleJobSnapshot({ job: msg.job, queue: msg.queue });
      queryClient.setQueryData(["job"], { job: msg.job, queue: msg.queue });
    } else if (msg.type === "model_task") {
      queryClient.setQueryData(["model-task"], msg.task);
    } else if (msg.type === "videos") {
      void queryClient.invalidateQueries({ queryKey: ["videos"] });
    } else if (msg.type === "models") {
      queryClient.setQueryData(["models"], msg.data);
    } else if (msg.type === "storyboards") {
      void queryClient.invalidateQueries({ queryKey: ["storyboards"] });
    } else if (msg.type === "project_assets") {
      void queryClient.invalidateQueries({ queryKey: ["project-assets", msg.projectName] });
    } else if (msg.type === "watcher") {
      const prev = queryClient.getQueryData<WatcherStatus>(["watcher"]);
      queryClient.setQueryData(["watcher"], msg.status);
      if (
        msg.status.lastImported &&
        msg.status.lastImported.importedAt !== prev?.lastImported?.importedAt
      ) {
        toast.ok(`Auto-attached ${msg.status.lastImported.fileName} → Scene ${msg.status.lastImported.sceneIndex}`);
      }
    } else if (msg.type === "options") {
      void queryClient.invalidateQueries({ queryKey: ["options"] });
    }
  });

  ws.addEventListener("close", () => {
    connected = false;
    if (socket === ws) socket = null;
    if (reconnectTimer) clearTimeout(reconnectTimer);
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      retryDelay = Math.min(retryDelay * 2, 10_000);
      connectSocket();
    }, retryDelay);
  });

  ws.addEventListener("error", () => {
    ws.close();
  });
}
