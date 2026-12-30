import {
  Dialog,
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
} from "@phoenix/components";

import type { RetentionPolicyProject } from "./CreateRetentionPolicy";
import { CreateRetentionPolicy } from "./CreateRetentionPolicy";

/**
 * The dialog that creates a retention policy, optionally for one project.
 * Render it inside a modal overlay.
 */
export function NewRetentionPolicyDialog({
  project,
}: {
  /** The project the new policy applies to. */
  project?: RetentionPolicyProject;
}) {
  return (
    <Dialog>
      {({ close }) => (
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New Retention Policy</DialogTitle>
            <DialogTitleExtra>
              <DialogCloseButton slot="close" />
            </DialogTitleExtra>
          </DialogHeader>
          <CreateRetentionPolicy project={project} onCreate={close} />
        </DialogContent>
      )}
    </Dialog>
  );
}
