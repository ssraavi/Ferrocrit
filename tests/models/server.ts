/** Runs the notes application of `tests/notes` for the models. */
import { mkdtempSync, rmSync } from "node:fs";
import { connect, createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const BINARY = fileURLToPath(
  new URL("../../build/notes", import.meta.url),
);

/** A response, with its body as text and as JSON when it is JSON. */
export interface Reply {
  status: number;
  text: string;
  json: unknown;
}

/** A row as the application returns it. */
export interface Note {
  id: number;
  title: string;
  score: number | null;
  votes: number;
  done: boolean;
}

/** Finds a TCP port that nobody listens on. */
function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const probe = createServer();
    probe.once("error", reject);
    probe.listen(0, "127.0.0.1", () => {
      const address = probe.address();
      const port = typeof address === "object" ? address?.port : 0;
      probe.close(() => resolve(port ?? 0));
    });
  });
}

/** One running server with its own empty database. */
export class Server {
  private constructor(
    private readonly folder: string,
    private readonly child: ReturnType<typeof Bun.spawn>,
    private readonly port: number,
  ) {}

  /** Starts a server and waits until it answers. */
  static async start(): Promise<Server> {
    const folder = mkdtempSync(join(tmpdir(), "ferrocrit-"));
    const port = await freePort();
    const child = Bun.spawn(
      [BINARY, String(port), join(folder, "notes.db")],
      { stdout: "ignore", stderr: "inherit" },
    );
    const server = new Server(folder, child, port);
    for (let attempt = 0; attempt < 500; attempt += 1) {
      try {
        await server.call("GET", "/count");
        return server;
      } catch {
        await Bun.sleep(5);
      }
    }
    await server.stop();
    throw new Error("the server did not start; build it first");
  }

  /** Sends one request; `body` is JSON text. */
  async call(method: string, path: string, body?: string): Promise<Reply> {
    const response = await fetch(`http://127.0.0.1:${this.port}${path}`, {
      method,
      body,
      headers: body === undefined
        ? {}
        : { "Content-Type": "application/json" },
    });
    const text = await response.text();
    const type = response.headers.get("Content-Type") ?? "";
    const json: unknown = type.includes("json") ? JSON.parse(text) : null;
    return { status: response.status, text, json };
  }

  /**
   * Writes bytes to a new connection and reads until the server closes it.
   * Fails when the server keeps it open for two seconds.
   */
  raw(bytes: string): Promise<string> {
    return new Promise((resolve, reject) => {
      const socket = connect(this.port, "127.0.0.1");
      const chunks: Buffer[] = [];
      socket.setTimeout(2000, () => {
        socket.destroy(new Error("the connection stayed open"));
      });
      socket.on("data", (chunk) => chunks.push(chunk));
      socket.on("error", reject);
      socket.on("close", () => resolve(Buffer.concat(chunks).toString()));
      socket.write(bytes);
    });
  }

  /** Reads every note, newest first. */
  async notes(): Promise<Note[]> {
    return (await this.call("GET", "/notes")).json as Note[];
  }

  /** Stops the server and removes its database. */
  async stop(): Promise<void> {
    this.child.kill("SIGKILL");
    await this.child.exited;
    rmSync(this.folder, { recursive: true, force: true });
  }
}
