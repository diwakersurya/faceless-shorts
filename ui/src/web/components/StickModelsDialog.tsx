import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { Heading } from "@astryxdesign/core/Heading";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { type SvgProp, api } from "../api";
import { toast } from "../toast";
import { ModelLogsButton } from "./ModelTaskLogsModal";

const s = stylex.create({
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(112px, 1fr))",
    gap: "var(--spacing-2)",
  },
  propCard: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    gap: 6,
    padding: "var(--spacing-2)",
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "#FAF7F0",
    color: "#1C1C20",
  },
  svgBox: {
    width: 48,
    height: 48,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
  },
});

function renderInlineSvg(svg: string, accent = "#E23E34") {
  return svg
    .replaceAll('stroke="accent"', `stroke="${accent}"`)
    .replaceAll('fill="accent"', `fill="${accent}"`)
    .replaceAll('fill="paper"', 'fill="#FAF7F0"')
    .replaceAll('stroke="paper"', 'stroke="#FAF7F0"');
}

export function StickModelsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [propsList, setPropsList] = useState<SvgProp[]>([]);
  const [loading, setLoading] = useState(false);
  const [newPropNames, setNewPropNames] = useState("");
  const [generatingProps, setGeneratingProps] = useState(false);

  const reload = async () => {
    setLoading(true);
    try {
      const res = await api.stickModels();
      setPropsList(res.props);
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : "Could not load SVG props library");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) void reload();
  }, [open]);

  if (!open) return null;

  const handleGenerateProps = async () => {
    const names = newPropNames
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
    if (!names.length) {
      toast.bad("Enter one or more comma-separated prop names (e.g. scooter, chalkboard).");
      return;
    }
    setGeneratingProps(true);
    try {
      const res = await api.generateSvgProps(names);
      setPropsList(res.props);
      setNewPropNames("");
      const count = Object.keys(res.saved).length;
      toast.ok(count > 0 ? `Generated ${count} reusable SVG prop${count === 1 ? "" : "s"}` : "All requested props already exist");
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : "Could not generate SVG props");
    } finally {
      setGeneratingProps(false);
    }
  };

  return (
    <Dialog isOpen onOpenChange={(isOpen) => !isOpen && onClose()} width={820}>
      <DialogHeader title="Reusable SVG Props & Accessories" onOpenChange={(isOpen) => !isOpen && onClose()} />
      <VStack gap={4} paddingInline={4} paddingBlockEnd={4} style={{ maxHeight: "78vh", overflowY: "auto" }}>
        <HStack justify="between" align="center" gap={3} wrap="wrap">
          <Text size="sm" color="secondary">
            Code-drawn outline SVG props and wearable accessories shared across all unified models and stickman stories.
          </Text>
          <ModelLogsButton label="View agy Logs" />
        </HStack>

        <Card padding={4}>
          <VStack gap={3}>
            <HStack justify="between" align="center" gap={2} wrap="wrap">
              <Heading level={4}>SVG Library ({propsList.length})</Heading>
              <Badge label="Reusable across all videos" variant="neutral" />
            </HStack>
            <HStack gap={2} align="end" wrap="wrap">
              <div style={{ flex: 1, minWidth: 240 }}>
                <TextInput
                  label="Generate new SVG props (1 agy call)"
                  placeholder="e.g. scooter, biryani_pot, chalkboard"
                  value={newPropNames}
                  onChange={setNewPropNames}
                />
              </div>
              <Button
                label="Generate SVGs via agy"
                variant="secondary"
                size="sm"
                icon={<Sparkles size={14} />}
                onClick={handleGenerateProps}
                isLoading={generatingProps}
              />
            </HStack>

            {loading ? (
              <Text size="sm" color="secondary">Loading SVG library...</Text>
            ) : (
              <div {...stylex.props(s.grid)}>
                {propsList.map((p) => (
                  <div key={p.id} {...stylex.props(s.propCard)}>
                    <div
                      {...stylex.props(s.svgBox)}
                      dangerouslySetInnerHTML={{ __html: renderInlineSvg(p.svg) }}
                    />
                    <Text size="sm" weight="medium">{p.id}</Text>
                    <Badge label={p.source} variant={p.source === "custom" ? "info" : "neutral"} />
                  </div>
                ))}
              </div>
            )}
          </VStack>
        </Card>

        <HStack justify="end">
          <Button label="Close" variant="secondary" size="sm" onClick={onClose} />
        </HStack>
      </VStack>
    </Dialog>
  );
}
