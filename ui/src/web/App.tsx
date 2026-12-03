import { AppShell } from "@astryxdesign/core/AppShell";
import { Banner } from "@astryxdesign/core/Banner";
import { HStack } from "@astryxdesign/core/HStack";
import { IconButton } from "@astryxdesign/core/IconButton";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Clapperboard, Settings } from "lucide-react";
import { useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router";
import type { MyModel, SavedProject, Video } from "./api";
import { Library } from "./components/Library";
import { ModelEditor } from "./components/ModelEditor";
import { RenderProgress } from "./components/RenderProgress";
import { SettingsDialog } from "./components/SettingsDialog";
import { TimelineStudio } from "./components/TimelineStudio";
import { ToastBridge } from "./components/ToastBridge";
import { VideoDialog } from "./components/VideoDialog";
import { useJob, useMyModels, useOptions, useVideos } from "./queries";
import { type AppView, exportPath, modelPath, parseVideoParam, studioPath, viewFromPathname } from "./route";

const s = stylex.create({
  page: {
    maxWidth: 1380,
    marginInline: "auto",
  },
  navSwitcher: {
    minWidth: 290,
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
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [studioKey, setStudioKey] = useState(0);
  const [loaded, setLoaded] = useState<SavedProject | null>(null);
  const [seedModel, setSeedModel] = useState<MyModel | null>(null);

  const view = viewFromPathname(location.pathname);
  const exportCount = videos?.length ?? 0;

  const studioElement = (
    <TimelineStudio
      key={studioKey}
      options={options.data}
      busy={job?.state === "running"}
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
            <HStack gap={3} align="center">
              <div {...stylex.props(s.navSwitcher)}>
                <SegmentedControl
                  label="Workspace view"
                  size="sm"
                  value={view}
                  onChange={(v) => {
                    const next = v as AppView;
                    if (next === "studio") navigate(studioPath("story"));
                    else if (next === "models") navigate(modelPath());
                    else navigate(exportPath());
                  }}
                >
                  <SegmentedControlItem value="studio" label="Studio" />
                  <SegmentedControlItem value="models" label={modelsCount > 0 ? `Models (${modelsCount})` : "Models"} />
                  <SegmentedControlItem value="exports" label={exportCount > 0 ? `Exports (${exportCount})` : "Exports"} />
                </SegmentedControl>
              </div>
              <HStack gap={1}>
                <IconButton label="Preferences" tooltip="Preferences" icon={<Settings size={18} />} variant="ghost" isDisabled={!options.data} onClick={() => setSettingsOpen(true)} />
              </HStack>
            </HStack>
          }
        />
      }
      banner={options.isError ? <Banner status="error" container="section" title="Studio backend is not ready" description={options.error.message} /> : undefined}
    >
      <div {...stylex.props(s.page)}>
        <VStack gap={3}>
          {job && <RenderProgress job={job} queue={queue} />}
          <Routes>
            <Route path="/" element={<Navigate to="/studio" replace />} />
            <Route path="/studio/:step?" element={studioElement} />
            <Route path="/models/:id?" element={modelsElement} />
            <Route path="/exports/:video?" element={exportsElement} />
            <Route path="*" element={<Navigate to="/studio" replace />} />
          </Routes>
        </VStack>
      </div>
      {settingsOpen && options.data && <SettingsDialog options={options.data} onClose={() => setSettingsOpen(false)} />}
      <ToastBridge />
    </AppShell>
  );
}
