import {
  Button,
  Dialog,
  Modal,
  ModalOverlay,
  Text,
  View,
} from "@phoenix/components";
import {
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@phoenix/components/core/dialog";

/**
 * Asked before a task with unsaved changes is replaced by another prompt,
 * evaluator or new draft chosen from the task menu.
 */
export function ConfirmReplaceTaskDialog({
  isOpen,
  onKeepEditing,
  onDiscard,
  title = "Discard task changes",
  message = "This replaces the unsaved changes in this task. This cannot be undone.",
  confirmLabel = "Discard changes",
}: {
  isOpen: boolean;
  onKeepEditing: () => void;
  onDiscard: () => void;
  title?: string;
  message?: string;
  confirmLabel?: string;
}) {
  return (
    <ModalOverlay
      isOpen={isOpen}
      onOpenChange={(open) => {
        if (!open) onKeepEditing();
      }}
    >
      <Modal size="S">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{title}</DialogTitle>
            </DialogHeader>
            <View padding="size-200">
              <Text>{message}</Text>
            </View>
            <DialogFooter>
              <Button variant="default" onPress={onKeepEditing}>
                Keep editing
              </Button>
              <Button variant="danger" onPress={onDiscard}>
                {confirmLabel}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}
