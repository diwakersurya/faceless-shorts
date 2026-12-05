import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import type { Options } from "../api";

type ToolEntry = {
  name: string;
  cost: string;
  role: string;
  details: string;
  status: "ready" | "missing" | "cloud" | "optional";
  statusLabel: string;
};

/** Clear guide modal showing every software dependency in Faceless Shorts and its exact role. */
export function StackInfoDialog({ options, onClose }: { options?: Options; onClose: () => void }) {
  const agyReady = Boolean(options?.agy?.available);
  const ffmpegReady = Boolean(options?.ffmpeg?.available);
  const geminiReady = Boolean(options?.gemini?.configured);
  const heygenReady = Boolean(options?.heygen?.configured);
  const macosReady = Boolean(options?.macos?.available);

  const tools: ToolEntry[] = [
    {
      name: "Antigravity CLI (agy)",
      cost: "Local CLI",
      role: "Viral Scripts, Character Portraits & Custom Stickman SVG Assets",
      details:
        "Runs locally in the terminal (streamed live via WebSocket) to draft storyboards, generate or refine consistent character portraits, and create reusable SVG characters, backgrounds, and props.",
      status: agyReady ? "ready" : "missing",
      statusLabel: agyReady ? "Installed" : "Not Found",
    },
    {
      name: "Remotion + FFmpeg",
      cost: "Free ($0)",
      role: "Path 1 Faceless Reel Composability, Ken Burns, Post-FX & MP4 Encoding",
      details:
        "FFmpeg renders final 1080×1920 MP4 reels with Ken Burns motion, xfade transitions, color grading, ASS karaoke subtitles, and audio ducking. Every project also exports remotion_composition.json for Remotion composability (remotion/FacelessReel.tsx).",
      status: ffmpegReady ? "ready" : "missing",
      statusLabel: ffmpegReady ? "Installed" : "Not Found (brew install ffmpeg)",
    },
    {
      name: "macOS Built-in TTS & Edge-TTS",
      cost: "Free ($0)",
      role: "Offline & Neural Voiceovers (English & Hindi) with Word Timestamps",
      details:
        "macOS TTS (say) runs 100% offline with zero credits or rate limits (including Hindi Lekha and English voices). Edge-TTS provides neural voices with automatic fallback to macOS TTS.",
      status: macosReady ? "ready" : "optional",
      statusLabel: macosReady ? "Ready (Offline + Edge)" : "Edge-TTS Ready",
    },
    {
      name: "Stickman Comic Engine (Python + Pillow + CairoSVG)",
      cost: "Free ($0)",
      role: "Path 3 Instant Multi-Actor Stickman Video Renderer",
      details:
        "Renders 12+ character silhouettes, 16+ illustrated backgrounds, 67+ SVG props, dynamic comic speech bubbles, lip-sync, and camera framing completely offline in seconds.",
      status: "ready",
      statusLabel: "Built-in",
    },
    {
      name: "Bun + React / Astryx",
      cost: "Free ($0)",
      role: "Local Web Studio UI, SQLite Storyboards & Downloads Inbox Watcher",
      details:
        "Serves this web app locally, stores storyboards in SQLite, watches your Downloads folder for AI video clips (Path 2), and streams live render & agy CLI logs over WebSocket.",
      status: "ready",
      statusLabel: "Running",
    },
    {
      name: "Optional Cloud AI Video (Gemini Veo / HeyGen / Flow)",
      cost: "Optional / Paid",
      role: "Path 2 Rich AI Video Generation with Consistent Portrait Models",
      details:
        "Use Gemini Web / Flow (free inbox watcher) or configure Gemini / HeyGen keys in Settings for rich AI video scenes driven by your Models Studio portraits and attributes.",
      status: "optional",
      statusLabel: geminiReady || heygenReady ? "Configured" : "Optional",
    },
  ];

  const badgeVariant = (st: ToolEntry["status"]) => {
    if (st === "ready") return "success" as const;
    if (st === "missing") return "error" as const;
    if (st === "cloud") return "info" as const;
    return "neutral" as const;
  };

  return (
    <Dialog isOpen onOpenChange={(open) => !open && onClose()} width={760}>
      <DialogHeader title="Software Stack & Dependencies" onOpenChange={(open) => !open && onClose()} />
      <VStack gap={3} paddingInline={4} paddingBlockEnd={4} style={{ maxHeight: "75vh", overflowY: "auto" }}>
        <Text size="sm" color="secondary">
          Faceless Shorts combines local free tools and optional cloud services. Here is every piece of software it depends on and its exact role:
        </Text>

        <VStack gap={2}>
          {tools.map((tool) => (
            <Card key={tool.name} padding={3}>
              <VStack gap={1}>
                <HStack justify="between" align="center" wrap="wrap" gap={2}>
                  <HStack gap={2} align="center" wrap="wrap">
                    <Text size="sm" weight="medium">
                      {tool.name}
                    </Text>
                    <Badge label={tool.cost} variant="neutral" />
                  </HStack>
                  <Badge label={tool.statusLabel} variant={badgeVariant(tool.status)} />
                </HStack>
                <Text size="sm" weight="medium">
                  Role: {tool.role}
                </Text>
                <Text size="sm" color="secondary">
                  {tool.details}
                </Text>
              </VStack>
            </Card>
          ))}
        </VStack>

        <HStack justify="end">
          <Button label="Close" variant="secondary" size="sm" onClick={onClose} />
        </HStack>
      </VStack>
    </Dialog>
  );
}
