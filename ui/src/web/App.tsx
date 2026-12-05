import { AppShell } from "@astryxdesign/core/AppShell";
import { Badge } from "@astryxdesign/core/Badge";
import { Banner } from "@astryxdesign/core/Banner";
import { HStack } from "@astryxdesign/core/HStack";
import { IconButton } from "@astryxdesign/core/IconButton";
import { SideNav, SideNavItem, SideNavSection } from "@astryxdesign/core/SideNav";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Clapperboard, Film, FolderKanban, ImageIcon, Layers, PenTool, Settings, Sparkles, Users } from "lucide-react";
import { useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router";
import type { MyModel, SavedProject, Video } from "./api";
import { Library } from "./components/Library";
import { ModelEditor } from "./components/ModelEditor";
import { RenderProgress } from "./components/RenderProgress";
import { SettingsDialog } from "./components/SettingsDialog";
import { StackInfoDialog } from "./components/StackInfoDialog";
import { StoryboardsLibrary } from "./components/StoryboardsLibrary";
import { TimelineStudio } from "./components/TimelineStudio";
import { ToastBridge } from "./components/ToastBridge";
import { VideoDialog } from "./components/VideoDialog";
import { FLOW_CONFIGS, FLOW_ORDER, type FlowId, detectFlow } from "./flowConfig";
import { useJob, useMyModels, useOptions, useStoryboards, useVideos } from "./queries";
import { exportPath, modelPath, parseStoryboardParam, parseVideoParam, storyboardsPath, studioPath, viewFromPathname } from "./route";

const FLOW_ICONS: Record<FlowId, typeof ImageIcon> = {
  faceless: ImageIcon,
  ai_video: Sparkles,
  stickman: PenTool,
};

function readInitialFlow(): FlowId {
  try {
    const raw = JSON.parse(localStorage.getItem("faceless-shorts-ui.studio") || "{}");
    if (typeof raw?.videoEngine === "string") return detectFlow(raw.videoEngine);
  } catch {}
  return "faceless";
}

const s = stylex.create({
  page: {
    maxWidth: 1380,
    marginInline: "auto",
  },
  navSwitcher: {
    minWidth: 380,
  },
  logoBadge: {
    width: 30,
    height: 30,
    borderRadius: 9,
    backgroundColor: "var(--studio-accent)",
    color: "#ffffff",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    boxShadow: "0 2px 10px var(--studio-accent-glow)",
  },
});

function ExportsRoute({
  videos,
  onNewReel,
  onEditProject,
}: {
  videos: Video[] | undefined;
  onNewReel: () => void;
  onEditProject: (project: SavedProject) => void;
}) {
  const { video } = useParams();
  const validVideo = parseVideoParam(video);
  return (
    <>
      <Library videos={videos} onNewReel={onNewReel} />
      {validVideo && <VideoDialog name={validVideo} videos={videos} onEditProject={onEditProject} />}
    </>
  );
}

export function App() {
  const location = useLocation();
  const navigate = useNavigate();
  const options = useOptions();
  const jobData = useJob().data;
  const job = jobData?.job ?? null;
  const queue = jobData?.queue ?? [];
  const videos = useVideos().data?.videos;
  const modelsCount = useMyModels().data?.models.length ?? 0;
  const [searchParams] = useSearchParams();
  const storyboardList = useStoryboards().data?.storyboards;
  const storyboardsCount = storyboardList?.length ?? 0;
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [stackOpen, setStackOpen] = useState(false);
  const [studioKey, setStudioKey] = useState(0);
  const [activeFlow, setActiveFlow] = useState<FlowId>(readInitialFlow);
  const [loaded, setLoaded] = useState<SavedProject | null>(null);
  const [seedModel, setSeedModel] = useState<MyModel | null>(null);

  const view = viewFromPathname(location.pathname);
  const exportCount = videos?.length ?? 0;

  // A project opened by URL (Storyboards library, copy, reload) brings the studio into its own flow.
  const routeSbId = view === "studio" ? parseStoryboardParam(searchParams.get("storyboard")) : null;
  const routeSb = routeSbId ? storyboardList?.find((sb) => sb.id === routeSbId) : undefined;
  if (routeSb && routeSb.flow !== activeFlow) setActiveFlow(routeSb.flow);

  const selectFlow = (flowId: FlowId) => {
    if (view === "studio" && flowId === activeFlow) return;
    // Projects belong to one flow: switching flow leaves the open project and starts a new one there.
    if (flowId !== activeFlow) {
      setLoaded(null);
      setSeedModel(null);
    }
    setActiveFlow(flowId);
    navigate(studioPath("story"));
  };

  const studioElement = (
    <TimelineStudio
      key={studioKey}
      options={options.data}
      busy={job?.state === "running"}
      activeFlow={activeFlow}
      onFlowChange={setActiveFlow}
      loadedProject={loaded}
      initialModel={seedModel}
      onClearProject={() => {
        setLoaded(null);
        setSeedModel(null);
      }}
      onSettings={() => setSettingsOpen(true)}
      onModels={() => navigate(modelPath())}
    />
  );

  const modelsElement = options.data ? (
    <ModelEditor
      options={options.data}
      onUseInReel={(model) => {
        setLoaded(null);
        setSeedModel(model);
        setStudioKey((k) => k + 1);
        navigate(studioPath("story"));
      }}
      onOpenSettings={() => setSettingsOpen(true)}
    />
  ) : null;

  const exportsElement = (
    <ExportsRoute
      videos={videos}
      onNewReel={() => navigate(studioPath("story"))}
      onEditProject={(project) => {
        setSeedModel(null);
        setLoaded(project);
        setStudioKey((k) => k + 1);
        navigate(studioPath("storyboard"));
      }}
    />
  );

  return (
    <AppShell
      height="fill"
      contentPadding={4}
      topNav={
        <TopNav
          heading={
            <TopNavHeading
              heading="Reel Studio"
              logo={
                <span {...stylex.props(s.logoBadge)}>
                  <Clapperboard size={16} />
                </span>
              }
            />
          }
          endContent={
            <HStack gap={1} align="center">
              <IconButton label="Software Stack & Dependencies" tooltip="Software Stack & Dependencies" icon={<Layers size={18} />} variant="ghost" onClick={() => setStackOpen(true)} />
              <IconButton label="Preferences" tooltip="Preferences" icon={<Settings size={18} />} variant="ghost" isDisabled={!options.data} onClick={() => setSettingsOpen(true)} />
            </HStack>
          }
        />
      }
      sideNav={
        <SideNav>
          <SideNavSection title="Create Flows">
            {FLOW_ORDER.map((id) => {
              const cfg = FLOW_CONFIGS[id];
              const Icon = FLOW_ICONS[id];
              return (
                <SideNavItem
                  key={id}
                  label={cfg.label.replace(/^Path \d+ · /, "")}
                  icon={<Icon size={16} />}
                  isSelected={view === "studio" && activeFlow === id}
                  onClick={() => selectFlow(id)}
                />
              );
            })}
          </SideNavSection>
          <SideNavSection title="Library">
            <SideNavItem
              label="Projects"
              icon={<FolderKanban size={16} />}
              isSelected={view === "storyboards"}
              endContent={storyboardsCount > 0 ? <Badge label={String(storyboardsCount)} variant="neutral" /> : undefined}
              onClick={() => navigate(storyboardsPath())}
            />
            <SideNavItem
              label="Models"
              icon={<Users size={16} />}
              isSelected={view === "models"}
              endContent={modelsCount > 0 ? <Badge label={String(modelsCount)} variant="neutral" /> : undefined}
              onClick={() => navigate(modelPath())}
            />
            <SideNavItem
              label="Exports"
              icon={<Film size={16} />}
              isSelected={view === "exports"}
              endContent={exportCount > 0 ? <Badge label={String(exportCount)} variant="neutral" /> : undefined}
              onClick={() => navigate(exportPath())}
            />
          </SideNavSection>
        </SideNav>
      }
      banner={options.isError ? <Banner status="error" container="section" title="Studio backend is not ready" description={options.error.message} /> : undefined}
    >
      <div {...stylex.props(s.page)}>
        <VStack gap={3}>
          {job && <RenderProgress job={job} queue={queue} />}
          <Routes>
            <Route path="/" element={<Navigate to="/studio" replace />} />
            <Route path="/studio/:step?" element={studioElement} />
            <Route
              path="/projects"
              element={
                <StoryboardsLibrary
                  onNewBlank={() => {
                    setLoaded(null);
                    setSeedModel(null);
                    setStudioKey((k) => k + 1);
                    navigate(studioPath("story"));
                  }}
                />
              }
            />
            <Route path="/storyboards" element={<Navigate to="/projects" replace />} />
            <Route path="/models/:id?" element={modelsElement} />
            <Route path="/exports/:video?" element={exportsElement} />
            <Route path="*" element={<Navigate to="/studio" replace />} />
          </Routes>
        </VStack>
      </div>
      {settingsOpen && options.data && <SettingsDialog options={options.data} onClose={() => setSettingsOpen(false)} />}
      {stackOpen && <StackInfoDialog options={options.data} onClose={() => setStackOpen(false)} />}
      <ToastBridge />
    </AppShell>
  );
}
