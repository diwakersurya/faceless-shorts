// Every read and every change goes through here: one cache, one place for errors and refreshes.
import { MutationCache, QueryClient, useMutation, useQuery } from "@tanstack/react-query";
import type { CreateStoryboardPayload, EditModelPayload, ModelFields, RenderRequest, ReviseScriptRequest, ScriptRequest, Settings, UpdateStoryboardPayload } from "../shared/schema";
import { type Job, type QueuedJob, api } from "./api";
import { useNavigate } from "react-router";
import { exportPath } from "./route";
import { toast } from "./toast";
import { isSocketConnected } from "./ws";

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } },
  mutationCache: new MutationCache({ onError: (e) => toast.bad(e.message) }),
});

const TICK = 1500;

export const useOptions = () => useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: 30_000 });
export const useVideos = () => useQuery({ queryKey: ["videos"], queryFn: api.videos });
export const useModelTask = () =>
  useQuery({
    queryKey: ["model-task"],
    queryFn: async () => (await api.modelTask()).task,
  });

export const useClearModelTask = () =>
  useMutation({
    mutationFn: api.clearModelTask,
    onSuccess: (res) => {
      queryClient.setQueryData(["model-task"], res.task);
    },
  });

export const useMyModels = () => useQuery({ queryKey: ["models"], queryFn: api.myModels });
export const useStoryboards = () => useQuery({ queryKey: ["storyboards"], queryFn: api.storyboards });
export const useProjectAssets = (projectName: string | null | undefined) =>
  useQuery({
    queryKey: ["project-assets", projectName],
    queryFn: () => api.projectAssets(projectName!),
    enabled: Boolean(projectName),
  });

export const useRenderPlan = (request: RenderRequest | null, enabled: boolean) =>
  useQuery({
    queryKey: ["render-plan", request ? JSON.stringify(request) : null],
    queryFn: () => api.renderPlan(request!),
    enabled: enabled && Boolean(request),
    placeholderData: (prev) => prev,
    staleTime: 5_000,
  });

let lastState: Job["state"] | null = null;
let lastJobId: string | null = null;

/** Shared by WebSocket pushes and HTTP fallback: refreshes the library and notifies when a render ends. */
export function handleJobSnapshot(answer: { job: Job | null; queue: QueuedJob[] }) {
  const state = answer.job?.state ?? null;
  const id = answer.job?.id ?? null;
  if (lastState === "running" && state && (state !== "running" || id !== lastJobId)) {
    queryClient.invalidateQueries({ queryKey: ["videos"] });
    queryClient.invalidateQueries({ queryKey: ["render-plan"] });
    if (state === "done") toast.ok("Your short is ready");
    if (state === "failed") toast.bad("The short could not be made. The reason is shown above the log.");
  }
  lastState = state;
  lastJobId = id;
  return answer;
}

async function readJob() {
  return handleJobSnapshot(await api.job());
}

export const useJob = () =>
  useQuery({
    queryKey: ["job"],
    queryFn: readJob,
    // WebSocket pushes live updates; only fall back to polling if the socket is temporarily disconnected.
    refetchInterval: (q) => (!isSocketConnected() && (q.state.data?.job?.state === "running" || (q.state.data?.queue?.length ?? 0) > 0) ? TICK : false),
  });

const refreshJob = () => queryClient.invalidateQueries({ queryKey: ["job"] });

export const useStartRender = () =>
  useMutation({
    mutationFn: (request: RenderRequest) => api.start(request),
    onSuccess: (res) => {
      refreshJob();
      if (res.queued) toast.ok("Added to render queue");
    },
  });

export const useDraftScript = () => useMutation({ mutationFn: (request: ScriptRequest) => api.draftScript(request) });
export const useReviseScript = () => useMutation({ mutationFn: (request: ReviseScriptRequest) => api.reviseScript(request) });
export const useUploadFile = () => useMutation({ mutationFn: (file: File) => api.uploadFile(file) });

const keepStoryboards = (list: Awaited<ReturnType<typeof api.storyboards>>["storyboards"]) =>
  queryClient.setQueryData(["storyboards"], { storyboards: list });

export const useCreateStoryboard = () =>
  useMutation({
    mutationFn: (payload: CreateStoryboardPayload) => api.createStoryboard(payload),
    onSuccess: (res) => keepStoryboards(res.storyboards),
  });

export const useUpdateStoryboard = () =>
  useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: UpdateStoryboardPayload }) => api.updateStoryboard(id, payload),
    onSuccess: (res) => keepStoryboards(res.storyboards),
  });

export const useDuplicateStoryboard = () =>
  useMutation({
    mutationFn: ({ id, variantLabel }: { id: string; variantLabel?: string }) => api.duplicateStoryboard(id, variantLabel),
    onSuccess: (res) => {
      keepStoryboards(res.storyboards);
      toast.ok(`Created variant: ${res.storyboard.variantLabel || res.storyboard.name}`);
    },
  });

export const useDeleteStoryboard = () =>
  useMutation({
    mutationFn: (id: string) => api.deleteStoryboard(id),
    onSuccess: (res) => {
      keepStoryboards(res.storyboards);
      toast.ok("Project deleted");
    },
  });

export const useCancelRender = () =>
  useMutation({
    mutationFn: api.cancel,
    onSuccess: async () => {
      await refreshJob();
      toast.ok("Stopped. Clips made so far are kept and reused next time.");
    },
  });

export const useRemoveQueued = () =>
  useMutation({
    mutationFn: (id: string) => api.removeQueued(id),
    onSuccess: refreshJob,
  });

export const useDeleteVideo = () => {
  const navigate = useNavigate();
  return useMutation({
    mutationFn: api.deleteVideo,
    onSuccess: async () => {
      navigate(exportPath());
      await queryClient.invalidateQueries({ queryKey: ["videos"] });
      toast.ok("Short deleted");
    },
  });
};

const keepModels = (answer: Awaited<ReturnType<typeof api.myModels>>) => queryClient.setQueryData(["models"], answer);

export const useAddModel = () =>
  useMutation({
    mutationFn: ({ photo, fields }: { photo: File; fields: ModelFields }) => api.addModel(photo, fields),
    onSuccess: (answer) => {
      keepModels(answer);
      toast.ok(`${answer.changed?.name ?? "The model"} is ready to feature`);
    },
  });

export const useGenerateModel = () =>
  useMutation({
    mutationFn: (fields: ModelFields) => api.generateModel(fields),
    onSuccess: (answer) => {
      keepModels(answer);
      toast.ok(`${answer.changed?.name ?? "Model"} generated with AI`);
    },
  });

export const useEditModel = () =>
  useMutation({
    mutationFn: ({ id, fields }: { id: string; fields: EditModelPayload }) => api.editModel(id, fields),
    onSuccess: (answer, vars) => {
      keepModels(answer);
      toast.ok(vars.fields.editPrompt ? "Portrait refined with AI" : vars.fields.regenerate ? "Portrait regenerated with AI" : "Model saved");
    },
  });

export const useReplaceModelPhoto = () =>
  useMutation({
    mutationFn: ({ id, photo, fields }: { id: string; photo: File; fields: ModelFields }) => api.replaceModelPhoto(id, photo, fields),
    onSuccess: (answer) => {
      keepModels(answer);
      toast.ok("Model photo updated");
    },
  });

export const useDeleteModel = () =>
  useMutation({
    mutationFn: api.deleteModel,
    onSuccess: (answer) => {
      keepModels(answer);
      toast.ok(`${answer.changed?.name ?? "The model"} deleted`);
    },
  });

export const useSaveSettings = () =>
  useMutation({
    mutationFn: (settings: Settings) => api.saveSettings(settings),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["options"] });
      toast.ok("Settings saved");
    },
  });

export const useWatcherStatus = (enabled = true) =>
  useQuery({
    queryKey: ["watcher"],
    queryFn: api.watcherStatus,
    enabled,
  });

export const useStartWatcher = () =>
  useMutation({
    mutationFn: ({ storyboardId, folder }: { storyboardId: string; folder?: string }) => api.startWatcher(storyboardId, folder),
    onSuccess: (status) => {
      queryClient.setQueryData(["watcher"], status);
      toast.ok(`Watching ${status.folder} for downloaded clips`);
    },
  });

export const useStopWatcher = () =>
  useMutation({
    mutationFn: api.stopWatcher,
    onSuccess: (status) => {
      queryClient.setQueryData(["watcher"], status);
      toast.ok("Stopped watch-folder auto-import");
    },
  });
