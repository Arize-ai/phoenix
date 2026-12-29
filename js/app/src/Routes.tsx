import {
  createBrowserRouter,
  createRoutesFromElements,
  Navigate,
  Route,
  RouterContextProvider,
  type ShouldRevalidateFunction,
} from "react-router";
import { RouterProvider } from "react-router/dom";

import { buildRouteInfoCatalog } from "@phoenix/agent/tools/getRouteInfo/catalog";
import { registerRouteInfoCatalog } from "@phoenix/agent/tools/getRouteInfo/routeCatalogRegistry";
import {
  createDataRouterNavigationStateSource,
  registerRouterNavigationStateSource,
} from "@phoenix/agent/tools/navigation/routerStateRegistry";
import {
  EXPERIMENT_FILTER_CONDITION_PARAM,
  PROJECT_EVALUATOR_LABEL_PARAM,
  PROJECT_EVALUATOR_OUTPUT_PARAM,
} from "@phoenix/constants/searchParams";
import type { CopyFn } from "@phoenix/hooks/useMatchesWithCrumb";
import type { DatasetEvaluatorDetailsLoaderData } from "@phoenix/pages/dataset/evaluators/datasetEvaluatorDetailsLoader";
import { datasetEvaluatorDetailsLoader } from "@phoenix/pages/dataset/evaluators/datasetEvaluatorDetailsLoader";
import { DatasetEvaluatorDetailsPage } from "@phoenix/pages/dataset/evaluators/DatasetEvaluatorDetailsPage";
import { datasetEvaluatorsLoader } from "@phoenix/pages/dataset/evaluators/datasetEvaluatorsLoader";
import { DatasetEvaluatorsPage } from "@phoenix/pages/dataset/evaluators/DatasetEvaluatorsPage";
import {
  EVALUATOR_DETAILS_ROUTE_ID,
  EvaluatorTracePage,
} from "@phoenix/pages/dataset/evaluators/EvaluatorTracePage";
import {
  decisionLoader,
  type DecisionLoaderData,
} from "@phoenix/pages/decisions/decisionLoader";
import { DecisionPage } from "@phoenix/pages/decisions/DecisionPage";
import { DecisionsPage } from "@phoenix/pages/decisions/DecisionsPage";
import { AllEvaluatorsTab } from "@phoenix/pages/evaluators/all/AllEvaluatorsTab";
import { DatasetEvaluatorsTab } from "@phoenix/pages/evaluators/dataset-evaluators/DatasetEvaluatorsTab";
import { datasetEvaluatorsTabLoader } from "@phoenix/pages/evaluators/dataset-evaluators/datasetEvaluatorsTabLoader";
import { EvaluatorsLayout } from "@phoenix/pages/evaluators/EvaluatorsLayout";
import { ProjectEvaluatorsTab } from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTab";
import {
  committedExperimentLocationContext,
  experimentsLoader,
  revalidateExperiments,
} from "@phoenix/pages/experiments/experimentsLoader";
import type { ProjectEvaluatorCompareLoaderData } from "@phoenix/pages/project/evaluators/projectEvaluatorCompareLoader";
import {
  projectEvaluatorCompareLoader,
  shouldRevalidateProjectEvaluatorCompare,
} from "@phoenix/pages/project/evaluators/projectEvaluatorCompareLoader";
import { ProjectEvaluatorComparePage } from "@phoenix/pages/project/evaluators/ProjectEvaluatorComparePage";
import {
  PROJECT_EVALUATOR_COMPARE_ROUTE_ID,
  ProjectEvaluatorCompareTargetPage,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorCompareTargetPage";
import type { ProjectEvaluatorDetailsLoaderData } from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsLoader";
import {
  PROJECT_EVALUATOR_CRUMB_FALLBACK,
  projectEvaluatorDetailsLoader,
} from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsLoader";
import { ProjectEvaluatorDetailsPage } from "@phoenix/pages/project/evaluators/ProjectEvaluatorDetailsPage";
import {
  ProjectEvaluatorMetricsTab,
  ProjectEvaluatorOverviewTab,
  ProjectEvaluatorEvaluationsTab,
  ProjectEvaluatorTracesTab,
  ProjectEvaluatorVersionsTab,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorDetailsTabs";
import { ProjectEvaluatorEvaluationTargetPage } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluationTargetPage";
import { projectEvaluatorTabRouteId } from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import {
  PROJECT_EVALUATOR_DETAILS_ROUTE_ID,
  ProjectEvaluatorTracePage,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorTracePage";
import { PromptsLayout } from "@phoenix/pages/prompts/PromptsLayout";
import { RootLayout } from "@phoenix/pages/RootLayout";
import { BuiltInProviderDetailsDrawer } from "@phoenix/pages/settings/BuiltInProviderDetailsDrawer";
import { CustomProviderDetailsDrawer } from "@phoenix/pages/settings/CustomProviderDetailsDrawer";
import { settingsPromptsPageLoader } from "@phoenix/pages/settings/prompts/settingsPromptsPageLoader";
import { RetentionPolicyDetailsDrawer } from "@phoenix/pages/settings/RetentionPolicyDetailsDrawer";
import { SettingsSecretsPage } from "@phoenix/pages/settings/secrets/SettingsSecretsPage";
import { settingsSecretsPageLoader } from "@phoenix/pages/settings/secrets/settingsSecretsPageLoader";
import { settingsAgentsChatsLoader } from "@phoenix/pages/settings/settingsAgentsChatsLoader";
import { SettingsAIProvidersPage } from "@phoenix/pages/settings/SettingsAIProvidersPage";
import { settingsAIProvidersPageLoader } from "@phoenix/pages/settings/settingsAIProvidersPageLoader";
import { SettingsAnnotationsPage } from "@phoenix/pages/settings/SettingsAnnotationsPage";
import { settingsAnnotationsPageLoader } from "@phoenix/pages/settings/settingsAnnotationsPageLoader";
import { SettingsAPIKeysPage } from "@phoenix/pages/settings/SettingsAPIKeysPage";
import { SettingsDataPage } from "@phoenix/pages/settings/SettingsDataPage";
import { SettingsGeneralPage } from "@phoenix/pages/settings/SettingsGeneralPage";
import { SettingsMCPPage } from "@phoenix/pages/settings/SettingsMCPPage";
import { settingsModelsLoader } from "@phoenix/pages/settings/settingsModelsLoader";
import { SettingsModelsPage } from "@phoenix/pages/settings/SettingsModelsPage";
import { SettingsSandboxesPage } from "@phoenix/pages/settings/SettingsSandboxesPage";
import { settingsSandboxesPageLoader } from "@phoenix/pages/settings/settingsSandboxesPageLoader";
import { SettingsUsersPage } from "@phoenix/pages/settings/SettingsUsersPage";
import { UserDetailsDrawer } from "@phoenix/pages/settings/UserDetailsDrawer";
import {
  buildRouteNavigationCatalog,
  registerRouteNavigationCatalog,
} from "@phoenix/routing/routeNavigation";

import type {
  DatasetLoaderData,
  ProjectLoaderData,
  PromptLoaderData,
  SpanPlaygroundPageLoaderData,
} from "./pages";
import {
  AttachProjectEvaluatorPage,
  AuthenticatedRoot,
  authenticatedRootLoader,
  CopyCodeProjectEvaluatorPage,
  CopyDecisionProjectEvaluatorPage,
  DuplicateProjectEvaluatorPage,
  CopyLlmProjectEvaluatorPage,
  dashboardsLoader,
  DashboardsEmptyPage,
  DashboardsRoot,
  datasetLoader,
  DatasetMetricsPage,
  DatasetPage,
  DatasetsPage,
  EditProjectEvaluatorPage,
  ErrorElement,
  ExamplePage,
  examplesLoader,
  ExamplesPage,
  ChatPage,
  CompareTracesPage,
  ExperimentComparePage,
  ExperimentDetailPage,
  ExperimentsPage,
  ForgotPasswordPage,
  homeLoader,
  LoggedOutPage,
  LoginPage,
  NewCodeProjectEvaluatorPage,
  NewDecisionProjectEvaluatorPage,
  NewLlmFromTemplateProjectEvaluatorPage,
  NewLlmProjectEvaluatorPage,
  OAuth2ConsentPage,
  PlaygroundPage,
  playgroundPageLoader,
  ProfileAccountPage,
  ProfileAccessibilityPage,
  ProfileAPIKeysPage,
  ProfileAuthorizedApplicationsPage,
  ProfileGenerativeAIPage,
  ProfilePage,
  ProfilePreferencesPage,
  ProjectEvaluatorGalleryPage,
  ProjectEvaluatorsPage,
  projectEvaluatorsLoader,
  ProjectIndexPage,
  PROJECT_CRUMB_FALLBACK,
  projectLoader,
  ProjectMetricsPage,
  ProjectPage,
  ProjectSessionsPage,
  ProjectsPage,
  ProjectSpansPage,
  ProjectsRoot,
  ProjectTracesPage,
  PromptConfigPage,
  promptLoader,
  promptsLoader,
  PromptsPage,
  resetPasswordLoader,
  ResetPasswordPage,
  ResetPasswordWithTokenPage,
  SessionPage,
  SettingsDatasetsPage,
  settingsGeneralPageLoader,
  SettingsPage,
  SettingsPromptsPage,
  SettingsAgentsChatsTab,
  SettingsAgentsGeneralTab,
  SettingsAgentsPage,
  SettingsAgentsPermissionsTab,
  SettingsAgentsToolsTab,
  SettingsAgentsTracingTab,
  SpanPlaygroundPage,
  spanPlaygroundPageLoader,
  SupportPage,
  TracePage,
} from "./pages";
import { GraphQLPage } from "./pages/apis/GraphQLPage";
import { RestAPIPage } from "./pages/apis/RestAPIPage";
import { Layout } from "./pages/Layout";
import { layoutLoader } from "./pages/layoutLoader";
import { NotFoundPage } from "./pages/NotFound";
import { ProjectConfigPage } from "./pages/project/ProjectConfigPage";
import { ProjectRoot } from "./pages/project/ProjectRoot";
import { promptConfigLoader } from "./pages/prompt/promptConfigLoader";
import { PromptIndexPage } from "./pages/prompt/PromptIndexPage";
import { PromptLayout } from "./pages/prompt/PromptLayout";
import { PromptVersionDetailsPage } from "./pages/prompt/PromptVersionDetailsPage";
import { promptVersionLoader } from "./pages/prompt/promptVersionLoader";
import { promptVersionsLoader } from "./pages/prompt/promptVersionsLoader";
import { PromptVersionsPage } from "./pages/prompt/PromptVersionsPage";
import { datasetVersionsRedirectLoader } from "./pages/redirects/datasetVersionsRedirectLoader";
import { exampleRedirectLoader } from "./pages/redirects/exampleRedirectLoader";
import { projectRedirectLoader } from "./pages/redirects/projectRedirectLoader";
import { promptTagRedirectLoader } from "./pages/redirects/promptTagRedirectLoader";
import { sessionRedirectLoader } from "./pages/redirects/sessionRedirectLoader";
import { spanRedirectLoader } from "./pages/redirects/spanRedirectLoader";
import { traceRedirectLoader } from "./pages/redirects/traceRedirectLoader";
import { settingsDataPageLoader } from "./pages/settings/settingsDataPageLoader";
import { sessionLoader } from "./pages/trace/sessionLoader";

// Skip loader revalidation when only the URL search params or hash change.
// Why: some pages persist view state (e.g. a selected row) via setSearchParams,
// and react-router's default behavior is to re-run every matched loader on any
// navigation — including search-param-only updates — which causes avoidable
// network fetches on trivial UI interactions.
const revalidateOnPathChange: ShouldRevalidateFunction = ({
  currentUrl,
  nextUrl,
  defaultShouldRevalidate,
}) => {
  if (currentUrl.pathname === nextUrl.pathname) return false;
  return defaultShouldRevalidate;
};

// :projectId's loader depends only on its own param. Same-URL requests
// (useRevalidator) defer to the router's default so manual revalidation works.
export const revalidateOnProjectChange: ShouldRevalidateFunction = ({
  currentUrl,
  nextUrl,
  currentParams,
  nextParams,
  defaultShouldRevalidate,
}) => {
  if (currentUrl.href === nextUrl.href) return defaultShouldRevalidate;
  return currentParams.projectId !== nextParams.projectId;
};

// :datasetId's loader depends only on its own param, while the pages under it
// keep view state in search params that change on every keystroke.
export const revalidateOnDatasetChange: ShouldRevalidateFunction = ({
  currentUrl,
  nextUrl,
  currentParams,
  nextParams,
  defaultShouldRevalidate,
}) => {
  if (currentUrl.href === nextUrl.href) return defaultShouldRevalidate;
  return currentParams.datasetId !== nextParams.datasetId;
};

// The dataset loaders don't read the search string, so a change to only the
// search string, such as the experiments table's filter condition, skips them.
// Other navigations, including same-URL requests (useRevalidator), defer to
// the router's default, so dataset counts still refresh between tabs.
export const revalidateUnlessOnlySearchChanges: ShouldRevalidateFunction = ({
  currentUrl,
  nextUrl,
  defaultShouldRevalidate,
}) => {
  if (
    currentUrl.pathname === nextUrl.pathname &&
    currentUrl.search !== nextUrl.search
  ) {
    return false;
  }
  return defaultShouldRevalidate;
};

const EVALUATION_SELECTION_PARAMS = [
  PROJECT_EVALUATOR_OUTPUT_PARAM,
  PROJECT_EVALUATOR_LABEL_PARAM,
];

// The project evaluator details loader holds the evaluator's run summary, so a
// new time range refreshes it. The output and label chosen on the Evaluations
// tab only narrow what that tab already shows.
export const revalidateUnlessOnlyEvaluationSelectionChanges: ShouldRevalidateFunction =
  ({ currentUrl, nextUrl, defaultShouldRevalidate }) => {
    if (currentUrl.href === nextUrl.href) return defaultShouldRevalidate;
    const [currentHref, nextHref] = [currentUrl, nextUrl].map((url) => {
      const urlWithoutSelection = new URL(url);
      EVALUATION_SELECTION_PARAMS.forEach((param) =>
        urlWithoutSelection.searchParams.delete(param)
      );
      // Reads the same whether or not deleting a param re-encoded the rest.
      urlWithoutSelection.searchParams.sort();
      return urlWithoutSelection.href;
    });
    return currentHref === nextHref ? false : defaultShouldRevalidate;
  };

// :promptId's loader always revalidates so versions saved elsewhere show up,
// except when opening or switching versions of the same prompt: its query
// holds only the first page of the paginated versions list, so re-running it
// would drop the pages already scrolled in, including the version just clicked.
const revalidatePromptUnlessOpeningVersion: ShouldRevalidateFunction = ({
  currentUrl,
  nextUrl,
  currentParams,
  nextParams,
}) => {
  if (currentUrl.href === nextUrl.href) return true;
  const isOpeningVersion =
    currentParams.promptId === nextParams.promptId &&
    nextParams.versionId != null;
  return !isOpeningVersion;
};

// Shared by the traces and spans tabs, which both host the compare drawer
const compareTracesRouteHandle = {
  agentRoute: {
    label: "Compare Traces",
    description:
      "Compare two traces side by side, each with its own span tree and span details, to diff their trajectories. The compared traces are the repeated traceId search param (the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id) in left-to-right order; each one's selected span is the repeated selectedSpanNodeId search param at the same position.",
  },
};

/**
 * The evaluator creation slideovers. They nest under the evaluator list and,
 * again, under the gallery modal route, so a slideover opened from the gallery
 * dismisses back to the gallery (its parent route) while one opened from the
 * list dismisses back to the list. Elements, not route objects, so the router
 * flattens the fragment into whichever parent renders it.
 */
const projectEvaluatorCreationRoutes = (
  <>
    <Route
      path="new/template/:templateName"
      element={<NewLlmFromTemplateProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "New Project Evaluator From Template",
          description:
            "Create a project LLM evaluator directly from the selected evaluator template.",
        },
      }}
    />
    <Route
      path="new/llm"
      element={<NewLlmProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "New Project LLM Evaluator",
          description:
            "Author a new LLM-as-a-judge evaluator for a project from scratch.",
        },
      }}
    />
    <Route
      path="new/code"
      element={<NewCodeProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "New Project Code Evaluator",
          description:
            "Author a new Python or TypeScript code evaluator for a project from scratch.",
        },
      }}
    />
    <Route
      path="new/decision"
      element={<NewDecisionProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "New Project Decision Evaluator",
          description:
            "Author a new decision evaluator for a project, judged by a decision model that answers typed questions, from scratch or from a saved decision version.",
        },
      }}
    />
    <Route
      path="new/copy-llm/:evaluatorId"
      element={<CopyLlmProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "Copy LLM Evaluator Into Project",
          description:
            "Create a project evaluator seeded from an existing LLM evaluator. The evaluatorId route param uses the GraphQL Evaluator.id Relay node ID of the evaluator being copied.",
        },
      }}
    />
    <Route
      path="new/copy-code/:evaluatorId"
      element={<CopyCodeProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "Copy Code Evaluator Into Project",
          description:
            "Create a new, independent project code evaluator seeded from a copy of an existing code evaluator. The evaluatorId route param uses the GraphQL Evaluator.id Relay node ID of the evaluator being copied.",
        },
      }}
    />
    <Route
      path="new/copy-decision/:evaluatorId"
      element={<CopyDecisionProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "Copy Decision Evaluator Into Project",
          description:
            "Create a new, independent project decision evaluator seeded from a copy of an existing decision evaluator's decision version and scoring. The evaluatorId route param uses the GraphQL Evaluator.id Relay node ID of the evaluator being copied.",
        },
      }}
    />
    <Route
      path="new/duplicate/:projectEvaluatorId/:duplicateKind"
      element={<DuplicateProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "Duplicate Project Evaluator",
          description:
            "Create a new project evaluator from a copy of an existing LLM or decision project evaluator: its definition, input mapping and scope. The duplicateKind segment (llm or decision) names the kind the copy is created as; a copy of the other kind is converted from the source. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
        },
      }}
    />
    <Route
      path="new/attach/:evaluatorId"
      element={<AttachProjectEvaluatorPage />}
      handle={{
        agentRoute: {
          label: "Add Existing Code Evaluator To Project",
          description:
            "Add an existing code evaluator to a project as the same, shared evaluator, so edits to it apply everywhere it runs. The evaluatorId route param uses the GraphQL Evaluator.id Relay node ID of the evaluator being added.",
        },
      }}
    />
  </>
);

export const appRouteObjects = createRoutesFromElements(
  <Route path="/" errorElement={<ErrorElement />} element={<RootLayout />}>
    {/*
        Using /v1/* below redirects all /v1/* routes that don't have a GET method to the root path.
        In particular, this redirects /v1/traces to the root path (/). This route is for the
        OpenTelemetry trace collector, but users sometimes accidentally try to access Phoenix
        through this URL in their browser, leading to confusion. This redirect helps prevent
        those issues by sending them to the main application.
      */}
    <Route path="/v1/*" element={<Navigate to="/" replace />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/oauth2/consent" element={<OAuth2ConsentPage />} />
    {/*
        When authentication is enabled the server handles /oauth2/authorize
        before the SPA ever sees it. This route only renders when the server
        is running without authentication and falls through to the SPA — the
        page then shows an "authentication is not enabled" fallback instead
        of crashing on an unknown route.
      */}
    <Route path="/oauth2/authorize" element={<OAuth2ConsentPage />} />
    <Route path="/logout" element={<LoggedOutPage />} />
    <Route
      path="/reset-password"
      element={<ResetPasswordPage />}
      loader={resetPasswordLoader}
    />
    <Route
      path="/reset-password-with-token"
      element={<ResetPasswordWithTokenPage />}
    />
    <Route path="/forgot-password" element={<ForgotPasswordPage />} />
    <Route
      element={<AuthenticatedRoot />}
      loader={authenticatedRootLoader}
      shouldRevalidate={revalidateOnPathChange}
    >
      <Route
        element={<Layout />}
        loader={layoutLoader}
        shouldRevalidate={revalidateOnPathChange}
      >
        <Route
          path="/profile"
          handle={{
            crumb: () => "Profile",
            agentRoute: {
              label: "Profile",
              description:
                "Open personal account settings, API keys, connected applications, display preferences, accessibility options, and local storage.",
            },
          }}
          element={<ProfilePage />}
        >
          <Route
            path="account"
            element={<ProfileAccountPage />}
            handle={{
              crumb: () => "Account",
              agentRoute: {
                label: "Profile Account",
                description:
                  "View your email and role, update your username, and reset your local password.",
              },
              navigation: {
                section: "Profile",
                label: "Account",
                description: "Username, email, role, and password",
                icon: "Person",
                requiresViewer: true,
              },
            }}
          />
          <Route
            path="api-keys"
            element={<ProfileAPIKeysPage />}
            handle={{
              crumb: () => "API Keys",
              agentRoute: {
                label: "Profile API Keys",
                description:
                  "Create, view, and revoke personal API keys for programmatic access.",
              },
              navigation: {
                section: "Profile",
                label: "API Keys",
                description: "Personal keys for programmatic access",
                icon: "Key",
                requiresViewer: true,
              },
            }}
          />
          <Route
            path="apps"
            element={<ProfileAuthorizedApplicationsPage />}
            handle={{
              crumb: () => "Apps",
              agentRoute: {
                label: "Profile Apps",
                description:
                  "Review and revoke OAuth applications connected to your Phoenix account.",
              },
              navigation: {
                section: "Profile",
                label: "Apps",
                description: "OAuth apps connected to your account",
                icon: "Link2",
                requiresViewer: true,
              },
            }}
          />
          <Route
            path="preferences"
            element={<ProfilePreferencesPage />}
            handle={{
              crumb: () => "Preferences",
              agentRoute: {
                label: "Profile Preferences",
                description:
                  "Choose your theme, timezone, code language, and package manager defaults, and see or clear what Phoenix keeps in this browser's local storage.",
              },
              navigation: {
                section: "Profile",
                label: "Preferences",
                description:
                  "Theme, timezone, code defaults, and local storage",
                icon: "Options",
              },
            }}
          />
          <Route
            path="accessibility"
            element={<ProfileAccessibilityPage />}
            handle={{
              crumb: () => "Accessibility",
              agentRoute: {
                label: "Profile Accessibility",
                description:
                  "Configure accessibility options and use native scrollbars from your browser and operating system.",
              },
              navigation: {
                section: "Profile",
                label: "Accessibility",
                description: "Native scrollbar and accessibility options",
                icon: "Eye",
              },
            }}
          />
          <Route
            path="generative-ai"
            element={<ProfileGenerativeAIPage />}
            handle={{
              crumb: () => "Generative AI",
              agentRoute: {
                label: "Profile Generative AI",
                description:
                  "Configure generative AI features: enable AI query for filter fields, choose the model — your browser's built-in on-device AI or a model provider with an API key — and manage the on-device model (download status, download it ahead of time, how to remove it).",
              },
              navigation: {
                section: "Profile",
                label: "Generative AI",
                description: "AI query and model configuration",
                icon: "Sparkles",
              },
            }}
          />
          <Route path="*" />
        </Route>
        <Route index loader={homeLoader} />
        <Route
          path="/projects"
          handle={{
            crumb: () => "Projects",
            agentRoute: {
              label: "Projects",
              description:
                "Browse the project list and open project-specific observability views.",
            },
            navigation: {
              section: "Pages",
              label: "Tracing",
              description: "Projects, traces, and spans",
              icon: "Trace",
            },
          }}
          element={<ProjectsRoot />}
        >
          <Route index element={<ProjectsPage />} />
          <Route
            path=":projectId"
            loader={projectLoader}
            shouldRevalidate={revalidateOnProjectChange}
            handle={{
              crumb: (data: ProjectLoaderData) =>
                data?.projectName ?? PROJECT_CRUMB_FALLBACK,
              agentRoute: {
                label: "Project Overview",
                description:
                  "Open a project's default overview, project home, and summary page.",
              },
              copy: (({ data, crumb }) => [
                {
                  name: "Project Name",
                  value: crumb,
                  iconKey: "Text",
                },
                {
                  name: "Project ID",
                  value: data.projectId,
                  iconKey: "ID",
                },
              ]) satisfies CopyFn<ProjectLoaderData>,
            }}
            element={<ProjectRoot />}
          >
            <Route index element={<ProjectIndexPage />} />
            <Route element={<ProjectPage />}>
              <Route
                path="traces"
                element={<ProjectTracesPage />}
                handle={{
                  agentRoute: {
                    label: "Project Traces",
                    description:
                      "Inspect project traces in the trace table and open trace details. Supports configurable metric charts shown above the table.",
                  },
                }}
              >
                <Route
                  path="compare"
                  element={<CompareTracesPage />}
                  handle={compareTracesRouteHandle}
                />
                <Route
                  path=":traceId"
                  element={<TracePage />}
                  handle={{
                    agentRoute: {
                      label: "Trace Details",
                      description:
                        "Inspect the span tree, spans, and trace view details for a single trace. The traceId route param uses the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id. Supports selecting a span with selectedSpanNodeId.",
                    },
                  }}
                />
              </Route>
              <Route
                path="spans"
                element={<ProjectSpansPage />}
                handle={{
                  agentRoute: {
                    label: "Project Spans",
                    description:
                      "Inspect the project span table and filter spans for a project. Supports configurable metric charts shown above the table.",
                  },
                }}
              >
                <Route
                  path="compare"
                  element={<CompareTracesPage />}
                  handle={compareTracesRouteHandle}
                />
                <Route
                  path=":traceId"
                  element={<TracePage />}
                  handle={{
                    agentRoute: {
                      label: "Trace Details",
                      description:
                        "Inspect the span tree, spans, and trace view details for a single trace. The traceId route param uses the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id. Supports selecting a span with selectedSpanNodeId.",
                    },
                  }}
                />
              </Route>
              <Route
                path="sessions"
                element={<ProjectSessionsPage />}
                handle={{
                  agentRoute: {
                    label: "Project Sessions",
                    description:
                      "Browse user or application sessions and the session list for a project. Supports configurable metric charts shown above the table, with a stats side panel showing session count, average session duration, and session annotation summaries.",
                  },
                }}
              >
                <Route
                  path=":sessionId"
                  element={<SessionPage />}
                  loader={sessionLoader}
                  shouldRevalidate={revalidateOnPathChange}
                  handle={{
                    agentRoute: {
                      label: "Session Details",
                      description:
                        "Inspect session traces, turns, and details for a single session. The sessionId route param uses the GraphQL ProjectSession.id Relay node ID, not ProjectSession.sessionId. Supports selecting a session trace span with selectedSpanNodeId.",
                    },
                  }}
                />
              </Route>
              <Route
                path="config"
                element={<ProjectConfigPage />}
                handle={{
                  agentRoute: {
                    label: "Project Configuration",
                    description:
                      "Configure project settings including display details, default tab, data retention policy assignment, and the annotation configs associated with this project alongside its annotations. Prefer this over the instance-wide annotation settings page when the annotation configs belong to a specific project.",
                  },
                }}
              />
              <Route
                path="metrics"
                element={<ProjectMetricsPage />}
                handle={{
                  agentRoute: {
                    label: "Project Metrics",
                    description:
                      "View project time-series metrics, token usage breakdowns, cache read/write token charts, evaluator cost and each evaluator's share of cost, time, and evaluations, and observability panels.",
                  },
                }}
              />
              <Route
                path="evaluators"
                element={<ProjectEvaluatorsPage />}
                loader={projectEvaluatorsLoader}
                // Time range changes are search-param writes; the table
                // refetches its own fragment for those, so re-running the
                // loader would fetch the first page twice.
                shouldRevalidate={revalidateOnPathChange}
                handle={{
                  agentRoute: {
                    label: "Project Evaluators",
                    description:
                      "Browse templates, create, and manage project evaluators — online evals that automatically run against live spans.",
                  },
                }}
              >
                {projectEvaluatorCreationRoutes}
                <Route
                  path="gallery"
                  element={<ProjectEvaluatorGalleryPage />}
                  handle={{
                    agentRoute: {
                      label: "Project Evaluator Gallery",
                      description:
                        "Browse evaluator templates by category (grounding and retrieval, agents, response quality, safety, user experience) and existing custom evaluators, then create a project evaluator from one. Opens as a modal over the project evaluators list.",
                    },
                  }}
                >
                  {projectEvaluatorCreationRoutes}
                </Route>
              </Route>
            </Route>
            {/* The evaluator details page is a full page rather than a tab,
                mirroring the dataset evaluator details route. The edit
                slideover nests beneath it so it opens over the details view. */}
            <Route
              path="evaluators"
              handle={{
                crumb: () => "evaluators",
                agentRoute: {
                  label: "Project Evaluators",
                  description:
                    "Create and manage project evaluators — online evals that automatically run against live spans.",
                },
              }}
            >
              <Route
                id={PROJECT_EVALUATOR_COMPARE_ROUTE_ID}
                path="compare"
                element={<ProjectEvaluatorComparePage />}
                loader={projectEvaluatorCompareLoader}
                shouldRevalidate={shouldRevalidateProjectEvaluatorCompare}
                handle={{
                  crumb: (data: ProjectEvaluatorCompareLoaderData) =>
                    data?.evaluatorAName && data?.evaluatorBName
                      ? `${data.evaluatorAName} vs ${data.evaluatorBName}`
                      : "compare",
                  agentRoute: {
                    label: "Compare Project Evaluators",
                    description:
                      "Compare two project evaluators: shared-result agreement and label overlap, coverage, and score or label distributions including evaluator-only results. Filter matching spans, traces, or sessions by matrix cell and inspect their details. Repeated evaluatorId search params are ordered ProjectEvaluator Relay node IDs.",
                  },
                }}
              >
                <Route
                  path=":targetId"
                  element={<ProjectEvaluatorCompareTargetPage />}
                  handle={{
                    agentRoute: {
                      label: "Evaluator Comparison Target Details",
                      description:
                        "Inspect a matching trace or session over an evaluator comparison. targetId is the trace ID for span and trace targets, or the ProjectSession Relay node ID for sessions.",
                    },
                  }}
                />
              </Route>
              <Route
                id={PROJECT_EVALUATOR_DETAILS_ROUTE_ID}
                path=":projectEvaluatorId"
                element={<ProjectEvaluatorDetailsPage />}
                loader={projectEvaluatorDetailsLoader}
                shouldRevalidate={
                  revalidateUnlessOnlyEvaluationSelectionChanges
                }
                handle={{
                  crumb: (data: ProjectEvaluatorDetailsLoaderData) =>
                    data?.evaluatorDisplayName ??
                    PROJECT_EVALUATOR_CRUMB_FALLBACK,
                  agentRoute: {
                    label: "Project Evaluator Details",
                    description:
                      "Inspect a project evaluator's configuration and scope policy — model, prompt template, or source code and sandbox for code evaluators, annotation output configs, input mapping, evaluation target, filter condition, sampling rate, enabled state, and whether tracing is on (the Advanced card) — a stats overview for the selected time range (evaluation run volume by status, scores and labels produced, LLM cost, last run and queue activity), its evaluations (each span, trace, or session it judged with the result it wrote, filterable by label, under charts of results over time, the label distribution, evaluated and failed evaluations, cost, and latency), its metrics over time (scores and labels produced, evaluation run volume, latency percentiles, and LLM cost), a code evaluator's version history with diffs, and the traces its own runs produced. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                  },
                }}
              >
                {/* Each tab is a nested route. The edit slideover nests
                    under every tab, so it opens over the tab it was opened
                    from and closing it returns there. */}
                <Route
                  id={projectEvaluatorTabRouteId("overview")}
                  element={<ProjectEvaluatorOverviewTab />}
                >
                  <Route index element={null} />
                  <Route
                    path="edit"
                    element={<EditProjectEvaluatorPage />}
                    handle={{
                      agentRoute: {
                        label: "Edit Project Evaluator",
                        description:
                          "Edit a project evaluator's definition and scope, and its advanced settings such as turning tracing of each evaluation on or off to save storage. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                      },
                    }}
                  />
                </Route>
                <Route
                  id={projectEvaluatorTabRouteId("evaluations")}
                  path="evaluations"
                  element={<ProjectEvaluatorEvaluationsTab />}
                  handle={{
                    agentRoute: {
                      label: "Project Evaluator Evaluations",
                      description:
                        "Browse a project evaluator's evaluations in the selected time range, newest first: each span, trace, or session it judged with the label, score, and explanation it wrote, and a link to the evaluator's own trace. Open a row to inspect the evaluated trace or session. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                    },
                  }}
                >
                  <Route path="edit" element={<EditProjectEvaluatorPage />} />
                  <Route
                    path=":targetId"
                    element={<ProjectEvaluatorEvaluationTargetPage />}
                    handle={{
                      agentRoute: {
                        label: "Project Evaluator Evaluation Target",
                        description:
                          "Inspect the trace or session a project evaluator's evaluation judged. targetId is the trace ID for span and trace evaluators, with the evaluated span selected by selectedSpanNodeId, or the ProjectSession Relay node ID for session evaluators.",
                      },
                    }}
                  />
                  <Route
                    path="evaluator-traces/:traceId"
                    element={<ProjectEvaluatorTracePage />}
                    handle={{
                      agentRoute: {
                        label: "Project Evaluator Evaluation Trace",
                        description:
                          "Inspect the trace a project evaluator wrote for one evaluation, over its Evaluations tab — its mapped inputs, model call or sandbox run, and parsed judgment. The traceId route param uses the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id.",
                      },
                    }}
                  />
                </Route>
                <Route
                  id={projectEvaluatorTabRouteId("versions")}
                  path="versions"
                  element={<ProjectEvaluatorVersionsTab />}
                  handle={{
                    agentRoute: {
                      label: "Project Evaluator Versions",
                      description:
                        "Browse a code project evaluator's version history and diff its source code between versions. Only code evaluators have versions. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                    },
                  }}
                >
                  <Route path="edit" element={<EditProjectEvaluatorPage />} />
                </Route>
                <Route
                  id={projectEvaluatorTabRouteId("traces")}
                  path="traces"
                  element={<ProjectEvaluatorTracesTab />}
                  handle={{
                    agentRoute: {
                      label: "Project Evaluator Traces",
                      description:
                        "Browse and filter the traces a project evaluator's own runs produced — each run's mapped inputs, model call or sandbox run, and parsed judgment. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                    },
                  }}
                >
                  <Route path="edit" element={<EditProjectEvaluatorPage />} />
                  <Route
                    path=":traceId"
                    element={<ProjectEvaluatorTracePage />}
                    handle={{
                      agentRoute: {
                        label: "Project Evaluator Trace",
                        description:
                          "Inspect one trace a project evaluator produced when it ran — its mapped inputs, model call or sandbox run, and parsed judgment. The traceId route param uses the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id. Supports selecting a span with selectedSpanNodeId.",
                      },
                    }}
                  />
                </Route>
                <Route
                  id={projectEvaluatorTabRouteId("metrics")}
                  path="metrics"
                  element={<ProjectEvaluatorMetricsTab />}
                  handle={{
                    agentRoute: {
                      label: "Project Evaluator Metrics",
                      description:
                        "Chart a project evaluator over the selected time range: the scores and labels it produced, evaluation run volume by status, latency percentiles, and LLM cost. The projectEvaluatorId route param uses the GraphQL ProjectEvaluator.id Relay node ID, not the underlying Evaluator.id.",
                    },
                  }}
                >
                  <Route path="edit" element={<EditProjectEvaluatorPage />} />
                </Route>
              </Route>
            </Route>
          </Route>
        </Route>
        <Route
          path="/dashboards"
          handle={{
            crumb: () => "Dashboards",
            agentRoute: {
              label: "Dashboards",
              description:
                "Browse dashboard-style metric views, charts, and project dashboards.",
            },
            navigation: {
              section: "Pages",
              label: "Dashboards",
              description: "Monitor projects and metrics",
              icon: "Grid",
            },
          }}
          element={<DashboardsRoot />}
          loader={dashboardsLoader}
          shouldRevalidate={(args) =>
            (Boolean(args.currentParams.projectId) &&
              !args.nextParams.projectId) ||
            revalidateOnPathChange(args)
          }
        >
          <Route index element={<DashboardsEmptyPage />} />
          <Route
            path="projects/:projectId"
            element={<ProjectMetricsPage />}
            handle={{
              agentRoute: {
                label: "Project Dashboard",
                description:
                  "View project dashboard metrics, charts, and observability panels.",
              },
            }}
          />
        </Route>
        <Route
          path="/datasets"
          handle={{
            crumb: () => "Datasets",
            agentRoute: {
              label: "Datasets",
              description:
                "Browse the dataset list used for experiments, evaluations, and eval data.",
            },
            navigation: {
              section: "Pages",
              label: "Datasets & Experiments",
              description: "Curate data and run experiments",
              icon: "Database",
            },
          }}
        >
          <Route
            index
            element={<DatasetsPage />}
            handle={{
              agentRoute: {
                label: "Datasets",
                description:
                  "Browse the dataset list used for experiments, evaluations, and eval data.",
              },
            }}
          />
          <Route
            path=":datasetId"
            loader={datasetLoader}
            shouldRevalidate={revalidateOnDatasetChange}
            handle={{
              crumb: (data: DatasetLoaderData) => data?.dataset?.name,
              crumbSearchParams: [EXPERIMENT_FILTER_CONDITION_PARAM],
              agentRoute: {
                label: "Dataset Experiments",
                description:
                  "View dataset experiments, experiment runs, and evaluation results. Filter experiments by name, metadata, and other fields with filter expressions.",
              },
              copy: ({ data }: { data: DatasetLoaderData }) => [
                {
                  name: "Dataset Name",
                  value: data?.dataset?.name,
                  iconKey: "Text" as const,
                },
                {
                  name: "Dataset ID",
                  value: data?.dataset?.id,
                  iconKey: "ID" as const,
                },
              ],
            }}
          >
            <Route
              element={<DatasetPage />}
              loader={datasetLoader}
              shouldRevalidate={revalidateUnlessOnlySearchChanges}
            >
              <Route
                index
                element={<ExperimentsPage />}
                loader={experimentsLoader}
                shouldRevalidate={revalidateExperiments}
              />
              <Route
                path="experiments"
                element={<ExperimentsPage />}
                loader={experimentsLoader}
                shouldRevalidate={revalidateExperiments}
                handle={{
                  agentRoute: {
                    label: "Dataset Experiments",
                    description:
                      "View dataset experiments, experiment runs, and evaluation results. Filter experiments by name, metadata, and other fields with filter expressions.",
                  },
                }}
              >
                <Route
                  path=":experimentId"
                  element={<ExperimentDetailPage />}
                  handle={{
                    agentRoute: {
                      label: "Experiment Details",
                      description:
                        "Inspect a single experiment, experiment run, and run details.",
                    },
                  }}
                />
              </Route>
              <Route
                path="examples"
                element={<ExamplesPage />}
                loader={examplesLoader}
                handle={{
                  agentRoute: {
                    label: "Dataset Examples",
                    description:
                      "Browse and edit dataset examples, add or delete rows, save changes as a new dataset version, and open the dataset's version history.",
                  },
                }}
              >
                <Route path=":exampleId" element={<ExamplePage />} />
              </Route>
              <Route path="versions" loader={datasetVersionsRedirectLoader} />
              <Route
                path="metrics"
                element={<DatasetMetricsPage />}
                handle={{
                  agentRoute: {
                    label: "Dataset Experiment Metrics",
                    description:
                      "View annotation scores, run latency, cost, token usage, and error rate charts across a dataset's recent experiments.",
                  },
                }}
              />
              <Route
                path="evaluators"
                element={<DatasetEvaluatorsPage />}
                loader={datasetEvaluatorsLoader}
                handle={{
                  crumb: () => "evaluators",
                  agentRoute: {
                    label: "Dataset Evaluators",
                    description:
                      "View dataset evaluators, evals, and evaluation configuration attached to a dataset.",
                  },
                }}
              />
            </Route>
            <Route
              path="evaluators"
              handle={{
                crumb: () => "evaluators",
                agentRoute: {
                  label: "Dataset Evaluators",
                  description:
                    "View dataset evaluators, evals, and evaluation configuration attached to a dataset.",
                },
              }}
            >
              <Route
                id={EVALUATOR_DETAILS_ROUTE_ID}
                path=":evaluatorId"
                element={<DatasetEvaluatorDetailsPage />}
                loader={datasetEvaluatorDetailsLoader}
                handle={{
                  crumb: (data: DatasetEvaluatorDetailsLoaderData) =>
                    data?.evaluatorDisplayName || "evaluator",
                  agentRoute: {
                    label: "Dataset Evaluator Details",
                    description:
                      "Inspect dataset evaluator details, evaluator configuration, and eval traces. The evaluatorId route param uses the GraphQL DatasetEvaluator.id, not the nested Evaluator.id.",
                  },
                }}
              >
                <Route
                  path=":traceId"
                  element={<EvaluatorTracePage />}
                  handle={{
                    agentRoute: {
                      label: "Evaluator Trace",
                      description:
                        "Inspect an evaluator trace, eval trace, and trace details associated with a dataset evaluator. The traceId route param uses the GraphQL Trace.traceId OpenTelemetry trace ID, not Trace.id. Supports selecting a span with selectedSpanNodeId.",
                    },
                  }}
                />
              </Route>
            </Route>
            <Route
              path="compare"
              element={<ExperimentComparePage />}
              handle={{
                crumb: () => "compare",
                agentRoute: {
                  label: "Compare Experiments",
                  description:
                    "Compare experiment results, runs, and evaluation metrics for a dataset.",
                },
              }}
            />
          </Route>
        </Route>
        <Route
          path="/playground"
          handle={{
            crumb: () => "Playground", // TODO: add playground name
            agentRoute: {
              label: "Playground",
              description:
                "Experiment with prompts, or compare LLM and code evaluators over a dataset; a page holds one kind of task, up to four side by side. Prompt tasks take the repeatable promptId, promptVersionId and promptTagName params, or experimentId to reopen an experiment. Evaluator tasks take evaluator0-evaluator3, datasetEvaluator0-datasetEvaluator3 or projectEvaluator0-projectEvaluator3 (the number is the task position) and taskKind=evaluator for a new draft. Decision models use state and Choice, Noul/Predicate, and Score questions. Both take datasetId, splitId, exampleId, selectedSpanNodeId, and selectedExampleId to open an example's run details.",
            },
            navigation: {
              section: "Pages",
              label: "Playground",
              description: "Experiment with prompts and models",
              icon: "PlayCircle",
            },
          }}
        >
          <Route
            index
            element={<PlaygroundPage />}
            loader={playgroundPageLoader}
            handle={{
              agentRoute: {
                label: "Playground",
                description:
                  "Experiment with prompts, or compare LLM and code evaluators over a dataset; a page holds one kind of task, up to four side by side. Prompt tasks take the repeatable promptId, promptVersionId and promptTagName params, or experimentId to reopen an experiment. Evaluator tasks take evaluator0-evaluator3, datasetEvaluator0-datasetEvaluator3 or projectEvaluator0-projectEvaluator3 (the number is the task position) and taskKind=evaluator for a new draft. Decision models use state and Choice, Noul/Predicate, and Score questions. Both take datasetId, splitId, exampleId, selectedSpanNodeId, and selectedExampleId to open an example's run details.",
              },
            }}
          />
          <Route
            path="spans/:spanId"
            element={<SpanPlaygroundPage />}
            loader={spanPlaygroundPageLoader}
            handle={{
              crumb: (data: SpanPlaygroundPageLoaderData) => {
                if (data?.span.__typename === "Span") {
                  return `span ${data?.span?.spanId}`;
                }
                return "span unknown";
              },
              agentRoute: {
                label: "Span Playground",
                description:
                  "Open a span in the prompt playground for span replay, prompt testing, and prompt experimentation. The spanId route param uses the GraphQL Span.id Relay node ID, not Span.spanId.",
              },
            }}
          />
        </Route>
        <Route
          path="/chat"
          element={<ChatPage />}
          handle={{
            crumb: () => "Chat",
            navigation: {
              section: "Pages",
              label: "Chat",
              description: "Chat directly with the configured models",
              icon: "MessageCircle",
            },
            agentRoute: {
              label: "Chat",
              description:
                "Chat directly with the configured models. Set a system prompt and tune temperature, top P, and max output tokens.",
            },
          }}
        />
        <Route
          path="/evaluators"
          handle={{
            crumb: () => "Evaluators",
            agentRoute: {
              label: "Evaluators",
              description:
                "Browse and manage evaluators, evals, and evaluation metrics, each on its own tab: project evaluators running online across projects, dataset evaluators across datasets, and both in one list.",
            },
            navigation: {
              section: "Pages",
              label: "Evaluators",
              description: "Evaluate application output",
              icon: "Scale",
            },
          }}
        >
          <Route
            index
            element={<Navigate to="/evaluators/project-evaluators" replace />}
          />
          <Route element={<EvaluatorsLayout />}>
            <Route
              path="project-evaluators"
              element={<ProjectEvaluatorsTab />}
              handle={{
                agentRoute: {
                  label: "Project Evaluators",
                  description:
                    "Every project evaluator running online across all projects: the shared evaluation queue, each evaluator's status, queued evaluations, lag, eval time share, failure rate and cost, each project's or evaluator's share of cost, time, and evaluations, and clearing every project's queue.",
                },
              }}
            />
            <Route
              path="dataset-evaluators"
              element={<DatasetEvaluatorsTab />}
              loader={datasetEvaluatorsTabLoader}
              handle={{
                agentRoute: {
                  label: "Dataset Evaluators",
                  description:
                    "Every dataset evaluator across all datasets: its dataset, kind, prompt or decision, model, and last update. Search matches evaluator or dataset names.",
                },
              }}
            />
            <Route
              path="all"
              element={<AllEvaluatorsTab />}
              handle={{
                agentRoute: {
                  label: "All Evaluators",
                  description:
                    "Every project evaluator and dataset evaluator in one list, newest first: the project or dataset each is attached to, its kind, and its status. Search matches evaluator, project, or dataset names.",
                },
              }}
            />
          </Route>
        </Route>
        <Route
          path="/prompts"
          handle={{
            crumb: () => "Prompts",
            agentRoute: {
              label: "Prompts",
              description:
                "Browse the prompt registry: saved prompts and saved decisions, each on its own tab, with their versions, labels, and tags.",
            },
            navigation: {
              section: "Pages",
              label: "Prompts",
              description: "Manage and version prompts and decisions",
              icon: "MessagesSquare",
            },
          }}
        >
          <Route element={<PromptsLayout />}>
            <Route
              index
              element={<PromptsPage />}
              loader={promptsLoader}
              handle={{
                agentRoute: {
                  label: "Prompts",
                  description:
                    "Browse the prompt registry, saved prompts, and prompt versions.",
                },
              }}
            />
            <Route
              path="decisions"
              element={<DecisionsPage />}
              handle={{
                agentRoute: {
                  label: "Decisions",
                  description:
                    "Browse, search, and label saved decisions, their models, versions, and tags.",
                },
              }}
            />
          </Route>
          <Route
            path="decisions"
            handle={{
              crumb: () => "Decisions",
              agentRoute: {
                label: "Decisions",
                description:
                  "Saved decisions: typed functions, versioned and tagged, that apps fetch by tag.",
              },
            }}
          >
            <Route
              path=":decisionId"
              loader={decisionLoader}
              shouldRevalidate={() => true}
              handle={{
                crumb: (data: DecisionLoaderData) =>
                  data?.decision?.__typename === "Decision"
                    ? data.decision.name
                    : "Decision unknown",
                copy: ({ data }: { data: DecisionLoaderData }) =>
                  data?.decision?.__typename === "Decision"
                    ? [
                        {
                          name: "Decision Name",
                          value: data.decision.name,
                          iconKey: "Text" as const,
                        },
                        {
                          name: "Decision ID",
                          value: data.decision.id,
                          iconKey: "ID" as const,
                        },
                      ]
                    : [],
                agentRoute: {
                  label: "Decision Details",
                  description:
                    "Inspect a saved decision, its state template, variables and questions, version history and tags, or open it in the playground.",
                },
              }}
            >
              <Route index element={<DecisionPage />} />
              <Route
                path="versions"
                element={<DecisionPage />}
                handle={{
                  agentRoute: {
                    label: "Decision Versions",
                    description:
                      "Browse decision versions and compare their definitions, questions, and model configuration.",
                  },
                }}
              />
              <Route
                path="config"
                element={<DecisionPage />}
                handle={{
                  agentRoute: {
                    label: "Decision Configuration",
                    description: "Manage saved decision version tags.",
                  },
                }}
              />
              <Route
                path="versions/:versionId"
                element={<DecisionPage />}
                handle={{ crumb: () => "Version" }}
              />
            </Route>
          </Route>
          <Route
            path=":promptId"
            loader={promptLoader}
            shouldRevalidate={revalidatePromptUnlessOpeningVersion}
            handle={{
              crumb: (data: PromptLoaderData) => {
                if (data?.prompt?.__typename === "Prompt") {
                  return data?.prompt?.name;
                }
                return "prompt unknown";
              },
              agentRoute: {
                label: "Prompt Details",
                description:
                  "View prompt details for a saved prompt, prompt versions, and prompt history.",
              },
              copy: ({ data }: { data: PromptLoaderData }) => {
                if (data?.prompt?.__typename === "Prompt") {
                  return [
                    {
                      name: "Prompt Name",
                      value: data.prompt.name,
                      iconKey: "Text" as const,
                    },
                    {
                      name: "Prompt ID",
                      value: data.prompt.id,
                      iconKey: "ID" as const,
                    },
                  ];
                }
                return [];
              },
            }}
          >
            <Route element={<PromptLayout />}>
              <Route index element={<PromptIndexPage />} />
              <Route
                path="versions"
                loader={promptVersionsLoader}
                element={<PromptVersionsPage />}
                handle={{
                  agentRoute: {
                    label: "Prompt Versions",
                    description:
                      "Browse prompt versions, prompt history, and saved prompt revisions.",
                  },
                }}
              >
                <Route
                  path=":versionId"
                  loader={promptVersionLoader}
                  element={<PromptVersionDetailsPage />}
                  handle={{
                    agentRoute: {
                      label: "Prompt Version Details",
                      description:
                        "Inspect a specific prompt version, revision, and prompt history entry, including its model configuration and version metadata.",
                    },
                  }}
                />
              </Route>
              <Route
                path="config"
                element={<PromptConfigPage />}
                loader={promptConfigLoader}
                handle={{
                  agentRoute: {
                    label: "Prompt Configuration",
                    description:
                      "Configure a saved prompt, prompt settings, labels, and prompt metadata.",
                  },
                }}
              />
            </Route>
          </Route>
        </Route>
        <Route
          path="/apis/rest"
          element={<RestAPIPage />}
          handle={{
            crumb: () => "REST API",
            agentRoute: {
              label: "REST API",
              description:
                "Open the Phoenix REST API reference, API docs, and OpenAPI documentation.",
            },
            navigation: {
              section: "Pages",
              label: "REST API",
              description: "REST API reference",
              icon: "Code",
            },
          }}
        />
        <Route
          path="/apis/graphql"
          element={<GraphQLPage />}
          handle={{
            crumb: () => "GraphQL",
            agentRoute: {
              label: "GraphQL",
              description:
                "Open the Phoenix GraphQL API explorer and GraphQL schema browser.",
            },
            navigation: {
              section: "Pages",
              label: "GraphQL",
              description: "GraphQL API explorer",
              icon: "GraphQL",
            },
          }}
        />
        <Route
          path="/support"
          element={<SupportPage />}
          handle={{
            crumb: () => "Support",
            agentRoute: {
              label: "Support",
              description:
                "Find Phoenix support resources, help, contact support, and troubleshooting links.",
            },
          }}
        />
        <Route
          path="/settings"
          element={<SettingsPage />}
          handle={{
            crumb: () => "Settings",
            agentRoute: {
              label: "Settings",
              description:
                "Open Phoenix instance settings, configuration, and admin settings.",
            },
          }}
        >
          <Route
            path="general"
            loader={settingsGeneralPageLoader}
            element={<SettingsGeneralPage />}
            handle={{
              crumb: () => "General",
              agentRoute: {
                label: "General Settings",
                description:
                  "Configure general Phoenix instance settings including hostname, platform version, and a usage summary of database size, span volume, and the default retention policy.",
              },
              navigation: {
                section: "Pages",
                label: "Settings",
                description: "Platform configuration",
                icon: "Options",
              },
            }}
          />
          <Route
            path="users"
            element={<SettingsUsersPage />}
            handle={{
              crumb: () => "Users",
              agentRoute: {
                label: "Users",
                description:
                  "Manage users and members: add or invite a user, change a user's role, reset a password, or delete a user.",
              },
            }}
          >
            <Route path=":userId" element={<UserDetailsDrawer />} />
          </Route>
          <Route
            path="api-keys"
            element={<SettingsAPIKeysPage />}
            handle={{
              crumb: () => "API Keys",
              agentRoute: {
                label: "API Keys",
                description:
                  "Manage API keys: create system API keys and view or revoke system and user API keys for programmatic access.",
              },
            }}
          />
          <Route
            path="mcp"
            element={<SettingsMCPPage />}
            handle={{
              crumb: () => "MCP",
              agentRoute: {
                label: "MCP",
                description:
                  "Set up the Model Context Protocol (MCP) server: copy the MCP endpoint URL and follow setup instructions to connect coding agents and MCP clients like Claude Code, Claude Desktop, Cursor, VS Code, and Codex.",
              },
            }}
          />
          <Route
            path="secrets"
            loader={settingsSecretsPageLoader}
            element={<SettingsSecretsPage />}
            handle={{
              crumb: () => "Secrets",
              agentRoute: {
                label: "Secrets",
                description:
                  "Manage write-only secrets used by Phoenix integrations, custom providers, sandboxes, and tools, and review saved credential encryption status.",
              },
            }}
          />
          <Route
            path="providers"
            loader={settingsAIProvidersPageLoader}
            element={<SettingsAIProvidersPage />}
            handle={{
              crumb: () => "AI Providers",
              agentRoute: {
                label: "AI Providers",
                description:
                  "Configure AI providers, custom providers, provider credentials, base URLs, default model, provider headers, and AI query (natural-language filter conditions using Browser AI or a model provider).",
              },
            }}
          >
            <Route
              path="built-in/:providerKey"
              element={<BuiltInProviderDetailsDrawer />}
              handle={{
                agentRoute: {
                  label: "AI Provider Details",
                  description:
                    "View a built-in AI provider's model types, credential environment variables, whether server credentials are set, dependencies, and built-in models. The providerKey route param is the GenerativeProviderKey enum value, such as OPENAI or ANTHROPIC.",
                },
              }}
            />
            <Route
              path="custom/:providerId"
              element={<CustomProviderDetailsDrawer />}
              handle={{
                agentRoute: {
                  label: "Custom Provider Details",
                  description:
                    "View a custom AI provider's configuration: provider string, SDK, base URL or endpoint, authentication, header names, model types and model names. The providerId route param is the GraphQL GenerativeModelCustomProvider.id Relay node ID.",
                },
              }}
            />
          </Route>
          <Route
            path="sandboxes"
            loader={settingsSandboxesPageLoader}
            element={<SettingsSandboxesPage />}
            handle={{
              crumb: () => "Sandboxes",
              agentRoute: {
                label: "Sandboxes",
                description:
                  "Configure sandbox providers and sandbox configurations for code execution, dependencies, environment variables, internet access, and timeouts.",
              },
            }}
          />
          <Route
            path="models"
            loader={settingsModelsLoader}
            element={<SettingsModelsPage />}
            handle={{
              crumb: () => "Models",
              agentRoute: {
                label: "Models",
                description:
                  "Manage model costs: the model name patterns, start dates, and per-token prices Phoenix uses to calculate LLM, decision, and embedding model costs. Search and filter built-in and custom model costs.",
              },
            }}
          />
          <Route
            path="datasets"
            element={<SettingsDatasetsPage />}
            handle={{
              crumb: () => "Datasets",
              agentRoute: {
                label: "Dataset Settings",
                description:
                  "Configure dataset labels, dataset settings, and labeling options.",
              },
            }}
          />
          <Route
            path="annotations"
            loader={settingsAnnotationsPageLoader}
            element={<SettingsAnnotationsPage />}
            handle={{
              crumb: () => "Annotations",
              agentRoute: {
                label: "Annotations",
                description:
                  "Configure the instance-wide catalog of annotation configs including categorical, continuous, and freeform annotation settings. For the annotation configs and annotations of one project, prefer that project's configuration page.",
              },
            }}
          />
          <Route
            path="data"
            element={<SettingsDataPage />}
            handle={{
              crumb: () => "Usage & Retention",
              agentRoute: {
                label: "Usage & Retention",
                description:
                  "See span volume over time, database size, spans per project, and the default retention policy, assign a retention policy to a project, and manage trace retention policies, including the default policy, policy names, schedules, maximum days, maximum trace counts, and assigned projects.",
              },
            }}
            loader={settingsDataPageLoader}
          >
            <Route
              path="policies/:policyId"
              element={<RetentionPolicyDetailsDrawer />}
            />
          </Route>
          <Route
            path="prompts"
            element={<SettingsPromptsPage />}
            loader={settingsPromptsPageLoader}
            handle={{
              crumb: () => "Prompts",
              agentRoute: {
                label: "Prompt Settings",
                description:
                  "Configure prompt labels, saved decision labels, and labeling options for prompts and decisions.",
              },
            }}
          />
          <Route
            path="agents"
            element={<SettingsAgentsPage />}
            handle={{
              crumb: () => "Agents",
              agentRoute: {
                label: "Agent Settings",
                description:
                  "Configure the assistant across topical tabs, each a nested route: General (enable assistant, model, floating button, temporary chats), tools (web search, subagents, GitHub token), permissions (assistant access, edit approvals), tracing (trace saving, export, attribution), and chats (retention rules, saved assistant sessions).",
              },
            }}
          >
            <Route index element={<SettingsAgentsGeneralTab />} />
            <Route path="tools" element={<SettingsAgentsToolsTab />} />
            <Route
              path="permissions"
              element={<SettingsAgentsPermissionsTab />}
            />
            <Route path="tracing" element={<SettingsAgentsTracingTab />} />
            <Route
              path="chats"
              element={<SettingsAgentsChatsTab />}
              loader={settingsAgentsChatsLoader}
            />
          </Route>
        </Route>
        <Route
          path="/redirects/spans/:span_otel_id"
          loader={spanRedirectLoader}
          errorElement={<ErrorElement />}
        />
        <Route
          path="/redirects/traces/:trace_otel_id"
          loader={traceRedirectLoader}
          errorElement={<ErrorElement />}
        />
        <Route
          path="/redirects/sessions/:session_id"
          loader={sessionRedirectLoader}
          errorElement={<ErrorElement />}
        />
        <Route
          path="/redirects/projects/:project_name"
          loader={projectRedirectLoader}
          errorElement={<ErrorElement />}
        />
        <Route
          path="/redirects/prompts/:promptId/tags/:tagName"
          loader={promptTagRedirectLoader}
          errorElement={<ErrorElement />}
        />
        <Route
          path="/redirects/datasets/:datasetId/examples/:externalId"
          loader={exampleRedirectLoader}
          errorElement={<ErrorElement />}
        />
        {/* Catch-all: render a 404 page for any unmatched URL. */}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Route>
  </Route>
);

registerRouteInfoCatalog({
  catalog: buildRouteInfoCatalog(appRouteObjects),
});
registerRouteNavigationCatalog({
  catalog: buildRouteNavigationCatalog(appRouteObjects),
});

const router = createBrowserRouter(appRouteObjects, {
  basename: window.Config.basename,
  async getContext(): Promise<RouterContextProvider> {
    // The router starts its initial load before createBrowserRouter returns.
    await Promise.resolve();
    const context = new RouterContextProvider();
    const { initialized, location, matches } = router.state;
    if (initialized) {
      context.set(committedExperimentLocationContext, {
        datasetId: matches.at(-1)?.params.datasetId,
        search: location.search,
      });
    }
    return context;
  },
});

// The navigation.goTo operation judges whether a navigation settled from the
// router's own state — the rendered pathname lags it whenever the destination
// page suspends inside the navigation transition.
registerRouterNavigationStateSource({
  source: createDataRouterNavigationStateSource({
    router,
    basename: window.Config.basename,
  }),
});

export function AppRoutes() {
  return <RouterProvider router={router} />;
}
