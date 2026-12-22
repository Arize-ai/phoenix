import { css } from "@emotion/react";
import { useState } from "react";

import { Button, Flex, Text, View } from "@phoenix/components";
import { ProjectToken } from "@phoenix/components/project";
import { tableCSS } from "@phoenix/components/table/styles";
import { useTimeFormatters } from "@phoenix/hooks/useTimeFormatters";
import {
  formatIntCompact,
  percentFormatter,
} from "@phoenix/utils/numberFormatUtils";

import type { RetentionPolicyOption } from "./ProjectRetentionPolicyMenu";
import { ProjectRetentionPolicyMenu } from "./ProjectRetentionPolicyMenu";
import type { RankedProjectUsage } from "./projectUsage";
import { UsageMeter } from "./UsageMeter";

/**
 * The number of projects listed before the rest are collapsed behind a
 * "Show all" button.
 */
const NUM_VISIBLE_PROJECTS = 10;

const projectUsageTableCSS = css`
  tbody td {
    height: var(--global-dimension-size-500);
    vertical-align: middle;
  }
`;

const shareCellCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
  min-width: var(--global-dimension-size-1600);
  .usage-meter {
    flex: 1 1 auto;
  }
`;

const shareTextCSS = css`
  flex: none;
  width: var(--global-dimension-size-600);
  text-align: right;
`;

const numericCellCSS = css`
  font-variant-numeric: tabular-nums;
`;

const footerCSS = css`
  padding: var(--global-dimension-size-100) var(--global-dimension-size-200);
  border-top: 1px solid var(--global-border-color-default);
`;

/**
 * Projects ranked by the spans they ingested, with their share of the spans,
 * retention policy and oldest trace.
 */
export function ProjectUsageTable({
  projects,
  retentionPolicyActions,
}: {
  /** Projects in the order to list them. */
  projects: readonly RankedProjectUsage[];
  /**
   * What a viewer who manages retention policies can do from a project's
   * row. Without it, each row shows its policy as text.
   */
  retentionPolicyActions?: {
    /** The policies a project can be assigned to. */
    policies: readonly RetentionPolicyOption[];
    onAssignPolicy: (params: {
      project: RankedProjectUsage;
      policyId: string;
    }) => void;
    /** Called to create a policy for a project. */
    onNewPolicy: (project: RankedProjectUsage) => void;
  };
}) {
  const { dateFormatter } = useTimeFormatters();
  const [isShowingAll, setIsShowingAll] = useState(false);
  const visibleProjects = isShowingAll
    ? projects
    : projects.slice(0, NUM_VISIBLE_PROJECTS);
  const numHiddenProjects = projects.length - visibleProjects.length;
  if (projects.length === 0) {
    return (
      <View padding="size-200">
        <Flex justifyContent="center">
          <Text color="text-700">No projects</Text>
        </Flex>
      </View>
    );
  }
  return (
    <>
      <table css={[tableCSS, projectUsageTableCSS]}>
        <thead>
          <tr>
            <th scope="col">Project</th>
            <th scope="col">Spans</th>
            <th scope="col">Share</th>
            <th scope="col">Retention policy</th>
            <th scope="col">Oldest trace</th>
          </tr>
        </thead>
        <tbody>
          {visibleProjects.map((project) => (
            <tr key={project.id}>
              <td>
                <ProjectToken
                  name={project.name}
                  gradientStartColor={project.gradientStartColor}
                  gradientEndColor={project.gradientEndColor}
                  maxWidth="240px"
                />
              </td>
              <td css={numericCellCSS}>{formatIntCompact(project.numSpans)}</td>
              <td>
                <div css={shareCellCSS}>
                  <UsageMeter
                    value={project.share}
                    maxValue={1}
                    label={`${project.name} share of spans`}
                  />
                  <Text css={shareTextCSS} color="text-700">
                    {percentFormatter(project.share * 100)}
                  </Text>
                </div>
              </td>
              <td>
                <Flex direction="row" alignItems="center" gap="size-100">
                  {retentionPolicyActions ? (
                    <ProjectRetentionPolicyMenu
                      projectName={project.name}
                      selectedPolicyId={project.retentionPolicyId}
                      selectedPolicyName={project.retentionPolicyName}
                      policies={retentionPolicyActions.policies}
                      onSelectPolicy={(policyId) =>
                        retentionPolicyActions.onAssignPolicy({
                          project,
                          policyId,
                        })
                      }
                      onNewPolicy={() =>
                        retentionPolicyActions.onNewPolicy(project)
                      }
                    />
                  ) : (
                    <Text>{project.retentionPolicyName}</Text>
                  )}
                  <Text color="text-700">
                    {project.isRetainedForever
                      ? "Kept forever"
                      : project.retentionRuleText}
                  </Text>
                </Flex>
              </td>
              <td>
                <Text color="text-700">
                  {project.oldestTraceStartTime
                    ? dateFormatter(project.oldestTraceStartTime)
                    : "--"}
                </Text>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {numHiddenProjects > 0 && (
        <div css={footerCSS}>
          <Button
            size="S"
            variant="quiet"
            onPress={() => setIsShowingAll(true)}
          >
            {`Show all ${projects.length} projects`}
          </Button>
        </div>
      )}
    </>
  );
}
