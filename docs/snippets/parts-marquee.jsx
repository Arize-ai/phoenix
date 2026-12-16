/*
  Rows of integrations or deployment targets that scroll sideways in a loop.
  Each part is a link with a small key that shows the mark from its card art
  (docs-cards/integrations/<logo>.avif), so a mark looks the same here as on
  its card, in both themes. docs/style.css holds the styles (`.px-parts`).

  Each row renders its list twice and moves by half its width, so the loop has
  no seam. The copy is hidden from assistive technology and the tab order.

  <PartsMarquee set="integrations" /> and <PartsMarquee set="deployments" />
  show the lists that the home and integrations pages share. To show another
  list, pass rows={[{ label, reverse, parts }]}, where each part is
  { name, href, logo } and logo is a card in cards.toml. Mintlify does not
  resolve one snippet export from inside another, so the lists live in the
  component.
*/

export const PartsMarquee = ({ set, rows }) => {
  const art = "https://storage.googleapis.com/arize-phoenix-assets/assets/images/docs-cards/integrations";
  const sets = {
    integrations: {
      className: "px-parts",
      rows: [
        {
          label: "Agent frameworks",
          parts: [
            { name: "LangGraph", href: "/docs/phoenix/integrations/python/langgraph", logo: "langgraph" },
            { name: "Claude Agent SDK", href: "/docs/phoenix/integrations/typescript/claude-agent-sdk", logo: "claude" },
            { name: "OpenAI Agents SDK", href: "/docs/phoenix/integrations/llm-providers/openai/openai-agents-sdk-tracing", logo: "openai" },
            { name: "Vercel AI SDK", href: "/docs/phoenix/integrations/typescript/vercel", logo: "vercel" },
            { name: "Mastra", href: "/docs/phoenix/integrations/typescript/mastra", logo: "mastra" },
            { name: "LlamaIndex", href: "/docs/phoenix/integrations/python/llamaindex", logo: "llamaindex" },
            { name: "LangChain", href: "/docs/phoenix/integrations/python/langchain", logo: "langchain" },
            { name: "CrewAI", href: "/docs/phoenix/integrations/python/crewai", logo: "crewai" },
            { name: "Google ADK", href: "/docs/phoenix/integrations/python/google-adk", logo: "adk" },
            { name: "Pydantic AI", href: "/docs/phoenix/integrations/python/pydantic", logo: "pydantic" },
            { name: "DSPy", href: "/docs/phoenix/integrations/python/dspy", logo: "dspy" },
            { name: "Microsoft Agent Framework", href: "/docs/phoenix/integrations/python/microsoft-agent-framework", logo: "microsoft" },
            { name: "Bedrock AgentCore", href: "/docs/phoenix/integrations/python/bedrock-agentcore", logo: "agentcore" },
            { name: "LiveKit Agents", href: "/docs/phoenix/integrations/python/livekit-agents", logo: "livekit" },
            { name: "Pipecat", href: "/docs/phoenix/integrations/python/pipecat", logo: "pipecat" },
          ],
        },
        {
          label: "Model providers",
          reverse: true,
          parts: [
            { name: "OpenAI", href: "/docs/phoenix/integrations/llm-providers/openai", logo: "openai" },
            { name: "Anthropic", href: "/docs/phoenix/integrations/llm-providers/anthropic", logo: "anthropic" },
            { name: "Amazon Bedrock", href: "/docs/phoenix/integrations/llm-providers/amazon-bedrock", logo: "bedrock" },
            { name: "Google Gemini", href: "/docs/phoenix/integrations/llm-providers/google-gen-ai", logo: "gemini" },
            { name: "Vertex AI", href: "/docs/phoenix/integrations/llm-providers/vertexai", logo: "vertexai" },
            { name: "Mistral AI", href: "/docs/phoenix/integrations/llm-providers/mistralai", logo: "mistral" },
            { name: "Groq", href: "/docs/phoenix/integrations/llm-providers/groq", logo: "groq" },
            { name: "xAI", href: "/docs/phoenix/integrations/llm-providers/xai", logo: "xai" },
            { name: "Ollama", href: "/docs/phoenix/integrations/llm-providers/ollama", logo: "ollama" },
            { name: "vLLM", href: "/docs/phoenix/integrations/llm-providers/vllm", logo: "vllm" },
            { name: "LiteLLM", href: "/docs/phoenix/integrations/llm-providers/litellm/litellm-tracing", logo: "litellm" },
            { name: "OpenRouter", href: "/docs/phoenix/integrations/llm-providers/openrouter/openrouter-broadcast", logo: "openrouter" },
          ],
        },
        {
          label: "Coding agents and app builders",
          parts: [
            { name: "Claude Code", href: "/docs/phoenix/integrations/coding-agents/claude-code", logo: "claudecode" },
            { name: "Codex", href: "/docs/phoenix/integrations/coding-agents/codex", logo: "codex" },
            { name: "Cursor", href: "/docs/phoenix/integrations/coding-agents/cursor", logo: "cursor" },
            { name: "GitHub Copilot", href: "/docs/phoenix/integrations/coding-agents/copilot", logo: "githubcopilot" },
            { name: "Gemini CLI", href: "/docs/phoenix/integrations/coding-agents/gemini", logo: "geminicli" },
            { name: "OpenCode", href: "/docs/phoenix/integrations/coding-agents/opencode", logo: "opencode" },
            { name: "n8n", href: "/docs/phoenix/integrations/platforms/n8n", logo: "n8n" },
            { name: "Dify", href: "/docs/phoenix/integrations/platforms/dify", logo: "dify" },
            { name: "Flowise", href: "/docs/phoenix/integrations/platforms/flowise", logo: "flowise" },
            { name: "Langflow", href: "/docs/phoenix/integrations/platforms/langflow", logo: "langflow" },
            { name: "Open WebUI", href: "/docs/phoenix/integrations/platforms/openwebui", logo: "openwebui" },
          ],
        },
      ],
    },
    deployments: {
      className: "px-parts px-parts--deploy",
      rows: [
        {
          parts: [
            { name: "Python", href: "/docs/phoenix/self-hosting/deployment-options/terminal", logo: "python" },
            { name: "Docker", href: "/docs/phoenix/self-hosting/deployment-options/docker", logo: "docker" },
            { name: "Kubernetes", href: "/docs/phoenix/self-hosting/deployment-options/kubernetes", logo: "kubernetes" },
            { name: "Helm", href: "/docs/phoenix/self-hosting/deployment-options/kubernetes-helm", logo: "helm" },
            { name: "AWS", href: "/docs/phoenix/self-hosting/deployment-options/aws-with-cloudformation", logo: "aws" },
            { name: "Azure", href: "/docs/phoenix/self-hosting/deployment-options/azure", logo: "azure" },
            { name: "Cloud Run", href: "/docs/phoenix/self-hosting/deployment-options/google-cloud-run", logo: "googlecloud" },
            { name: "Railway", href: "/docs/phoenix/self-hosting/deployment-options/railway", logo: "railway" },
            { name: "Render", href: "/docs/phoenix/self-hosting/deployment-options/render", logo: "render" },
          ],
        },
      ],
    },
  };
  const shown = rows ? { className: "px-parts", rows } : sets[set];
  const renderParts = ({ parts, copy }) => (
    <div className={copy ? "px-parts__items px-parts__items--copy" : "px-parts__items"} aria-hidden={copy ? "true" : undefined}>
      {parts.map((part) => (
        <a key={part.href} className="px-part" href={part.href} tabIndex={copy ? -1 : undefined}>
          <span className="px-part__mark">
            <img src={`${art}/${part.logo}.avif`} alt="" />
          </span>
          <span className="px-part__name">{part.name}</span>
        </a>
      ))}
    </div>
  );
  return (
    <div className={shown.className}>
      {shown.rows.map((row) => (
        <div key={row.label ?? "parts"} className="px-parts__row">
          {row.label ? <p className="px-parts__label">{row.label}</p> : null}
          <div className="px-parts__viewport">
            <div className={row.reverse ? "px-parts__marquee px-parts__marquee--reverse" : "px-parts__marquee"}>
              {renderParts({ parts: row.parts, copy: false })}
              {renderParts({ parts: row.parts, copy: true })}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};
