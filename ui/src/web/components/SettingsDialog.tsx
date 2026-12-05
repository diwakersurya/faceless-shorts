import { Button } from "@astryxdesign/core/Button";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { HStack } from "@astryxdesign/core/HStack";
import { InputGroup } from "@astryxdesign/core/InputGroup";
import { TextInput } from "@astryxdesign/core/TextInput";
import { VStack } from "@astryxdesign/core/VStack";
import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { settings } from "../../shared/schema";
import type { Options } from "../api";
import { useSaveSettings } from "../queries";

/** Settings for this computer: API keys for Google Gemini and HeyGen. */
export function SettingsDialog({ options, onClose }: { options: Options; onClose: () => void }) {
  const save = useSaveSettings();
  const [geminiKey, setGeminiKey] = useState(""); // saved keys are never sent back to the page
  const [geminiShown, setGeminiShown] = useState(false);
  const [heygenKey, setHeygenKey] = useState("");
  const [heygenShown, setHeygenShown] = useState(false);
  const savedFolder = options.downloadsFolder || "~/Downloads";
  const [downloadsFolder, setDownloadsFolder] = useState(savedFolder);

  const payload: { geminiKey?: string; heygenKey?: string; downloadsFolder?: string } = {};
  if (geminiKey.trim()) payload.geminiKey = geminiKey;
  if (heygenKey.trim()) payload.heygenKey = heygenKey;
  if (downloadsFolder.trim() !== savedFolder) payload.downloadsFolder = downloadsFolder.trim() || "~/Downloads";

  const parsed = settings.safeParse(payload);
  const problem = (field: string) => (parsed.success ? undefined : parsed.error.issues.find((i) => i.path[0] === field)?.message);
  const hasChanges = Boolean(geminiKey.trim() || heygenKey.trim() || downloadsFolder.trim() !== savedFolder);
  const ready = parsed.success && hasChanges && !save.isPending;

  const { configured: gConf, source: gSrc, ending: gEnd } = options.gemini;
  const gStatus = problem("geminiKey")
    ? ({ type: "error", message: problem("geminiKey") } as const)
    : geminiKey.trim() || !gConf
      ? undefined
      : ({
          type: "success",
          message: gSrc === "settings" ? `A key ending in ${gEnd} is saved.` : `Using the key ending in ${gEnd} from ${gSrc}, set where this app was started.`,
        } as const);

  const hg = options.heygen ?? { configured: false, source: null, ending: null };
  const hgStatus = problem("heygenKey")
    ? ({ type: "error", message: problem("heygenKey") } as const)
    : heygenKey.trim() || !hg.configured
      ? undefined
      : ({
          type: "success",
          message:
            hg.source === "settings"
              ? `A key ending in ${hg.ending} is saved.`
              : `Using the key ending in ${hg.ending} from ${hg.source}, set where this app was started.`,
        } as const);

  const close = (open: boolean) => {
    if (!open) onClose();
  };

  return (
    <Dialog isOpen onOpenChange={close} purpose="form" width={540}>
      <DialogHeader title="Settings" onOpenChange={close} />
      <form
        action={() => {
          if (ready) {
            save.mutate(parsed.data, {
              onSuccess: () => {
                setGeminiKey("");
                setHeygenKey("");
              },
            });
          }
        }}
      >
        <VStack gap={4} paddingInline={4} paddingBlockEnd={4}>
          <InputGroup
            label="Gemini API key"
            description="From aistudio.google.com/apikey. Scripts & voice-over work within Google's free limits; images & Veo video need billing. Kept locally on this computer."
            status={gStatus}
          >
            <TextInput
              label="Gemini key"
              isLabelHidden
              hasAutoFocus
              type={geminiShown ? "text" : "password"}
              value={geminiKey}
              onChange={setGeminiKey}
              autoComplete="off"
              hasSpellCheck={false}
              placeholder={gConf ? "Paste a new key to replace it" : "Paste your Gemini API key"}
              width="100%"
            />
            <Button label={geminiShown ? "Hide" : "Show"} icon={geminiShown ? <EyeOff size={16} /> : <Eye size={16} />} variant="secondary" onClick={() => setGeminiShown(!geminiShown)} />
          </InputGroup>
          {gSrc === "settings" && (
            <HStack>
              <Button label="Forget saved Gemini key" variant="ghost" size="sm" isDisabled={save.isPending} onClick={() => save.mutate({ geminiKey: "" })} />
            </HStack>
          )}

          <InputGroup
            label="HeyGen API key"
            description="From app.heygen.com/settings (Subscriptions & API). Enables HeyGen AI Video (heygen-video-1, 5–30s vertical 9:16 clips). Kept locally on this computer."
            status={hgStatus}
          >
            <TextInput
              label="HeyGen key"
              isLabelHidden
              type={heygenShown ? "text" : "password"}
              value={heygenKey}
              onChange={setHeygenKey}
              autoComplete="off"
              hasSpellCheck={false}
              placeholder={hg.configured ? "Paste a new key to replace it" : "Paste your HeyGen API key"}
              width="100%"
            />
            <Button label={heygenShown ? "Hide" : "Show"} icon={heygenShown ? <EyeOff size={16} /> : <Eye size={16} />} variant="secondary" onClick={() => setHeygenShown(!heygenShown)} />
          </InputGroup>
          {hg.source === "settings" && (
            <HStack>
              <Button label="Forget saved HeyGen key" variant="ghost" size="sm" isDisabled={save.isPending} onClick={() => save.mutate({ heygenKey: "" })} />
            </HStack>
          )}

          <InputGroup
            label="Downloads Folder (Mixamo & Browser Auto-Import)"
            description="Folder where Chrome saves downloaded Mixamo .fbx motions and clips. Defaults to ~/Downloads."
          >
            <TextInput
              label="Downloads folder"
              isLabelHidden
              value={downloadsFolder}
              onChange={setDownloadsFolder}
              placeholder="~/Downloads"
              width="100%"
            />
          </InputGroup>

          <HStack justify="end" gap={2}>
            <Button label="Close" variant="secondary" onClick={onClose} />
            <Button label="Save" type="submit" variant="primary" isDisabled={!ready} isLoading={save.isPending} />
          </HStack>
        </VStack>
      </form>
    </Dialog>
  );
}
