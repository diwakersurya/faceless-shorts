import { AppShell } from "@astryxdesign/core/AppShell";
import { Banner } from "@astryxdesign/core/Banner";
import { HStack } from "@astryxdesign/core/HStack";
import { IconButton } from "@astryxdesign/core/IconButton";
import { SegmentedControl, SegmentedControlItem } from "@astryxdesign/core/SegmentedControl";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Clapperboard, Settings, Users } from "lucide-react";
import { useState } from "react";
import type { SavedProject } from "./api";
import { Library } from "./components/Library";
import { ModelsDialog } from "./components/ModelsDialog";
import { RenderProgress } from "./components/RenderProgress";
import { SettingsDialog } from "./components/SettingsDialog";
import { TimelineStudio } from "./components/TimelineStudio";
import { ToastBridge } from "./components/ToastBridge";
import { VideoDialog } from "./components/VideoDialog";
import { useJob, useOptions, useVideos } from "./queries";
import { useRoute } from "./route";

const s = stylex.create({
  page: {
    maxWidth: 1380,
    marginInline: "auto",
  },
  navSwitcher: {
    minWidth: 210,
  },
});

export function App() {
  const route = useRoute();
  const options = useOptions();
  const jobData = useJob().data;
  const job = jobData?.job ?? null;
  const queue = jobData?.queue ?? [];
  const videos = useVideos().data?.videos;
  const [view, setView] = useState<"studio" | "library">("studio");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [modelsOpen, setModelsOpen] = useState(false);
  const [loaded, setLoaded] = useState<{ version: number; project: SavedProject } | null>(null);

  const exportCount = videos?.length ?? 0;

  return (
    <AppShell
      height="fill"
      contentPadding={4}
      topNav={
        <TopNav
          heading={<TopNavHeading heading="Reel Studio" logo={<Clapperboard size={20} />} />}
          endContent={
            <HStack gap={3} align="center">
              <div {...stylex.props(s.navSwitcher)}>
                <SegmentedControl label="Workspace view" size="sm" value={view} onChange={(v) => setView(v as "studio" | "library")}>
                  <SegmentedControlItem value="studio" label="Studio" />
                  <SegmentedControlItem value="library" label={exportCount > 0 ? `Exports (${exportCount})` : "Exports"} />
                </SegmentedControl>
              </div>
              <HStack gap={1}>
                <IconButton label="Characters & models" tooltip="Characters & models" icon={<Users size={18} />} variant="ghost" isDisabled={!options.data} onClick={() => setModelsOpen(true)} />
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
          {view === "studio" ? (
            <TimelineStudio
              key={loaded?.version ?? 0}
              options={options.data}
              busy={job?.state === "running"}
              loadedProject={loaded?.project ?? null}
              onClearProject={() => setLoaded(null)}
              onSettings={() => setSettingsOpen(true)}
              onModels={() => setModelsOpen(true)}
            />
          ) : (
            <Library videos={videos} onNewReel={() => setView("studio")} />
          )}
        </VStack>
      </div>
      {route.video && (
        <VideoDialog
          name={route.video}
          videos={videos}
          onEditProject={(project) => {
            setLoaded({ version: Date.now(), project });
            setView("studio");
          }}
        />
      )}
      {settingsOpen && options.data && <SettingsDialog options={options.data} onClose={() => setSettingsOpen(false)} />}
      {modelsOpen && options.data && <ModelsDialog options={options.data} onClose={() => setModelsOpen(false)} />}
      <ToastBridge />
    </AppShell>
  );
}
