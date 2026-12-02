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

/** Settings for this computer: the Gemini API key for Google's online models. */
export function SettingsDialog({ options, onClose }: { options: Options; onClose: () => void }) {
  const save = useSaveSettings();
  const [key, setKey] = useState(""); // a saved key is never sent to the page, so the field starts empty
  const [keyShown, setKeyShown] = useState(false);
  const parsed = settings.safeParse(key.trim() ? { geminiKey: key } : {});
  const problem = (field: string) => (parsed.success ? undefined : parsed.error.issues.find((i) => i.path[0] === field)?.message);
  const ready = parsed.success && key.trim() !== "" && !save.isPending;
  const { configured, source, ending } = options.gemini;
  const keyStatus = problem("geminiKey")
    ? ({ type: "error", message: problem("geminiKey") } as const)
    : key.trim() || !configured
      ? undefined // a new key is checked with Google when it is saved
      : ({ type: "success", message: source === "settings" ? `A key ending in ${ending} is saved.` : `Using the key ending in ${ending} from ${source}, set where this app was started.` } as const);
  const close = (open: boolean) => {
    if (!open) onClose();
  };
  return (
    <Dialog isOpen onOpenChange={close} purpose="form" width={520}>
      <DialogHeader title="Settings" onOpenChange={close} />
      <form
        action={() => {
          if (ready) save.mutate(parsed.data, { onSuccess: () => setKey("") });
        }}
      >
        <VStack gap={4} paddingInline={4} paddingBlockEnd={4}>
          <InputGroup
            label="Gemini API key"
            description="From aistudio.google.com/apikey. Gemini then writes scripts (free) and makes images and video (paid: the key needs billing set up). The key stays on the computer that runs this app."
            status={keyStatus}
          >
            <TextInput
              label="Key"
              isLabelHidden
              hasAutoFocus
              type={keyShown ? "text" : "password"}
              value={key}
              onChange={setKey}
              autoComplete="off"
              hasSpellCheck={false}
              placeholder={configured ? "Paste a new key to replace it" : "Paste the key"}
              width="100%"
            />
            <Button label={keyShown ? "Hide" : "Show"} icon={keyShown ? <EyeOff size={16} /> : <Eye size={16} />} variant="secondary" onClick={() => setKeyShown(!keyShown)} />
          </InputGroup>
          {source === "settings" && (
            <HStack>
              <Button label="Forget the saved key" variant="ghost" size="sm" isDisabled={save.isPending} onClick={() => save.mutate({ geminiKey: "" })} />
            </HStack>
          )}
          <HStack justify="end" gap={2}>
            <Button label="Close" variant="secondary" onClick={onClose} />
            <Button label="Save" type="submit" variant="primary" isDisabled={!ready} isLoading={save.isPending} />
          </HStack>
        </VStack>
      </form>
    </Dialog>
  );
}
