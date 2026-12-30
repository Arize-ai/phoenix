## Contents

- Get started
- Reference
- See Also



Daytona is the secure and elastic cloud infrastructure built for autonomous agents.

Daytona provides **computers for agents** — [sandboxes](./sandboxes.md) — containers and virtual machines with a dedicated filesystem, network stack, and allocated vCPU, RAM, and disk.

Sandboxes are the core component of the Daytona platform and provide compute for agents. A sandbox is an isolated computer that an agent uses to run code, edit files, and use its tools. Built on OCI/Docker compatibility and massive parallelization, sandboxes deliver consistent, predictable runtimes for AI, autonomous agents, and reinforcement learning.

- [Linux](./linux-sandboxes.md): Linux containers and virtual machines for running processes, executing code, and Linux-specific tools.
- [Windows](./windows-sandboxes.md): Windows virtual machines for running Windows applications and tooling.
- [macOS](https://www.daytona.com/docs/macos-sandboxes)
- [GPU](./gpu-sandboxes.md): NVIDIA and AMD GPUs for CUDA development, 3D and graphics workloads, and other GPU-accelerated compute.

## Get started

**Agent Prompt:**

```text
Set up Daytona v0 in this project. Before writing any Daytona code, verify the setup:

1. Install the Daytona agent skill and use its Daytona v0 instructions for all Daytona code:

    `npx skills add https://github.com/daytona/skills --skill daytona -y`

    If the skill cannot be installed or does not load in this session, read https://www.daytona.com/SKILL.md instead.

2. Check that the Daytona SDK is installed for the language used in this project. If not, install it.

    Python: `pip install "daytona[v0-sdk]>=2,<3"`
    TypeScript: `npm install @daytona/sdk@2`
    Ruby: `gem install daytona`
    Go: `go get github.com/daytona/clients/sdk-go@latest`
    Java: add the `io.daytona:sdk:0.244.0` dependency to `build.gradle.kts` or `pom.xml`

3. Check that DAYTONA_API_KEY is set in the shell environment. Do not open environment files. If not set, tell the user they need an API key and point them to https://app.daytona.io/dashboard/keys to create one.

4. Write a script that initializes the Daytona client, creates a sandbox with the v0 API (`daytona.v0.create()` in Python and TypeScript, `daytona.create` in Ruby, `client.Create(ctx, nil)` in Go, `daytona.create()` in Java), runs a "Hello World" program inside it, captures the output, and deletes the sandbox. Follow the skill and https://www.daytona.com/docs/v0/quickstart.md.

5. Run the script to verify the sandbox works.
```

1. **Create an account** → [app.daytona.io](https://app.daytona.io). New accounts can create only [GPU sandboxes](./gpu-sandboxes.md) on Daytona v0. For CPU sandboxes, follow the [Daytona v2 quickstart](https://www.daytona.com/docs/quickstart).
2. **Get an API key** → [app.daytona.io/dashboard/keys](https://app.daytona.io/dashboard/keys)
3. **Save the API key on your trusted host** → **DAYTONA_API_KEY** environment variable, or in a **.env** file for the Python, TypeScript, and Ruby SDKs. Never upload that file into a sandbox. For supported outbound HTTPS credentials used by sandbox code, [mount organization secrets](./secrets.md#use-a-secret-in-a-sandbox) instead. Keep local-signing credentials on a trusted backend.

4. **Install the Java SDK**

    **Gradle:**

    **build.gradle.kts:**

    ```kotlin
    dependencies {
        implementation("io.daytona:sdk:0.244.0")
    }
    ```

    **Maven:**

    **pom.xml:**

    ```xml
    <dependency>
      <groupId>io.daytona</groupId>
      <artifactId>sdk</artifactId>
      <version>0.244.0</version>
    </dependency>
    ```

5. **Create a sandbox and run code**

    ```java
    import io.daytona.sdk.Daytona;
    import io.daytona.sdk.Sandbox;
    import io.daytona.sdk.model.ExecuteResponse;

    public class Main {
        public static void main(String[] args) {
            try (Daytona daytona = new Daytona()) {
                Sandbox sandbox = daytona.create();

                ExecuteResponse response = sandbox.getProcess().codeRun("print(\"Hello World\")");
                System.out.println(response.getResult());
            }
        }
    }
    ```

## Reference

Daytona provides addresses, credentials, SDKs, APIs, and machine-readable docs for developers and agents that build on the platform.

| **Resource**       | **Reference**                                                                                                                                                                                           |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Dashboard**      | [app.daytona.io](https://app.daytona.io)                                                                                                                                                                |
| **API**            | [app.daytona.io/api](https://app.daytona.io/api), [Platform](../api/README.md#daytona-api) ([OpenAPI](https://www.daytona.com/docs/v0/openapi.json)), [Analytics](https://www.daytona.com/docs/v0/api/analytics) ([OpenAPI](https://www.daytona.com/docs/v0/analytics-openapi.json)) |
| **Toolbox**        | [Toolbox](../platform/architecture.md#sandbox-daemon), [Toolbox API](../api/README.md#daytona-toolbox) ([OpenAPI](https://www.daytona.com/docs/v0/toolbox-openapi.json))                                                                         |
| **Authentication** | [API keys](./authentication.md#get-an-api-key), [Environment variables](./authentication.md#environment-variables)                                                                              |
| **Sandboxes**      | [Linux](./linux-sandboxes.md), [Windows](./windows-sandboxes.md), [macOS](https://www.daytona.com/docs/macos-sandboxes), [GPU](./gpu-sandboxes.md)                                                                 |
| **SDKs**           | [TypeScript](../typescript-sdk/README.md), [Python](../python-sdk/README.md), [Ruby](../ruby-sdk/README.md), [Go](../go-sdk/README.md), [Java](./README.md)                                                       |
| **CLI**            | [Mac/Linux/Windows](../cli.md)                                                                                                                                                                       |
| **Skills**         | [Agent Skills](../platform/agent-skills.md)                                                                                                                                                                   |
| **Migration**      | [Upgrade to Daytona v2](./upgrade-to-v2.md)                                                                                                                                                         |
| **Markdown**       | Suffix any docs page with .md, for example [sandboxes.md](https://www.daytona.com/docs/v0/sandboxes.md)                                                                                                                        |

## See Also
- [Python SDK - getting-started](../python-sdk/getting-started.md)
- [TypeScript SDK - getting-started](../typescript-sdk/getting-started.md)
