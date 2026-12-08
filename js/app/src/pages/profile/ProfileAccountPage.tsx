import { Flex } from "@phoenix/components";
import { useViewer } from "@phoenix/contexts/ViewerContext";

import { QrSignInCard } from "./qrSignIn/QrSignInCard";
import { ViewerProfileCard } from "./ViewerProfileCard";

export function ProfileAccountPage() {
  const { viewer } = useViewer();

  return viewer ? (
    <Flex direction="column" gap="size-200">
      <ViewerProfileCard />
      {!window.Config.qrSignInDisabled && <QrSignInCard />}
    </Flex>
  ) : null;
}
