import { css } from "@emotion/react";
import { Link } from "react-router";

import { Flex, Icon, Icons, Text } from "@phoenix/components";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { AutomationTemplate } from "./automationTemplates";
import { AUTOMATION_TEMPLATES } from "./automationTemplates";

const templateGridCSS = css`
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: var(--global-dimension-size-150);
  list-style: none;
  margin: 0;
  padding: 0;
`;

const templateCardCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  height: 100%;
  box-sizing: border-box;
  padding: var(--global-dimension-size-200);
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-background-color-default);
  color: inherit;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
  transition: border-color 0.15s ease-in-out;
  &:hover,
  &:focus-visible,
  &[data-selected="true"] {
    border-color: var(--global-color-primary);
    outline: none;
  }
  .automation-template-card__icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: var(--global-dimension-size-400);
    height: var(--global-dimension-size-400);
    border-radius: var(--global-rounding-medium);
    background-color: var(--global-color-primary-100);
    color: var(--global-color-primary);
    font-size: var(--global-font-size-l);
    flex: none;
  }
`;

function TemplateIcon({ icon }: { icon: AutomationTemplate["icon"] }) {
  switch (icon) {
    case "AlertTriangle":
      return <Icons.AlertTriangle />;
    case "DollarSign":
      return <Icons.DollarSign />;
    case "Smile":
      return <Icons.Smile />;
    case "Scale":
      return <Icons.Scale />;
    case "PriceTags":
      return <Icons.PriceTags />;
    default:
      return assertUnreachable(icon);
  }
}

function TemplateCardBody({ template }: { template: AutomationTemplate }) {
  return (
    <>
      <Flex direction="row" gap="size-150" alignItems="center">
        <span className="automation-template-card__icon">
          <Icon svg={<TemplateIcon icon={template.icon} />} />
        </span>
        <Flex direction="column" minWidth={0}>
          <Text weight="heavy">{template.name}</Text>
          <Text size="XS" color="text-700">
            {template.cadence}
            {template.isReadOnly ? " · Read-only" : " · Writes annotations"}
          </Text>
        </Flex>
      </Flex>
      <Text size="S" color="text-700">
        {template.description}
      </Text>
    </>
  );
}

/**
 * The starter templates as a grid of cards. With `onTemplateSelect` each card
 * is a button that reports the pick; without it each card links to the new
 * automation form with the template applied.
 */
export function AutomationTemplateCards({
  selectedTemplateId,
  onTemplateSelect,
}: {
  selectedTemplateId?: string | null;
  onTemplateSelect?: (template: AutomationTemplate) => void;
}) {
  return (
    <ul css={templateGridCSS} aria-label="Starter templates">
      {AUTOMATION_TEMPLATES.map((template) => (
        <li key={template.id}>
          {onTemplateSelect ? (
            <button
              type="button"
              css={templateCardCSS}
              data-selected={template.id === selectedTemplateId}
              data-testid={`automation-template-${template.id}-card`}
              onClick={() => onTemplateSelect(template)}
            >
              <TemplateCardBody template={template} />
            </button>
          ) : (
            <Link
              css={templateCardCSS}
              to={`/automations/new?template=${template.id}`}
              data-testid={`automation-template-${template.id}-card`}
            >
              <TemplateCardBody template={template} />
            </Link>
          )}
        </li>
      ))}
    </ul>
  );
}
