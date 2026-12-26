/** One connection's requests are answered once each, in order. */
import {
  expect, g, generated, host, test, type Choice,
} from "@anomaly/tear/mbt";
import { Server } from "./server";

interface Step {
  /** `/sample` runs on the event loop and `/blocked` on a thread. */
  path: "/sample" | "/blocked" | "/nowhere";
  chunked: boolean;
}
interface Act { steps: Step[]; last: "close" | "http10" }

/** Writes request number `index`, whose body carries that number. */
function request(step: Step, index: number, act: Act): string {
  const isLast = index === act.steps.length - 1;
  const old = isLast && act.last === "http10";
  const body = `{"text":"n${index}","signed":0,"unsigned":0,"real":0,`
    + `"maybe":null,"list":[]}`;
  const chunked = step.chunked && !old;
  // An old client that asks to keep the connection still has to see it end.
  const connection = isLast && !old ? "close" : "keep-alive";
  return [
    `POST ${step.path} HTTP/1.${old ? 0 : 1}`,
    "Host: x",
    "Content-Type: application/json",
    `Connection: ${connection}`,
    chunked ? "Transfer-Encoding: chunked" : `Content-Length: ${body.length}`,
    "",
    chunked ? `${body.length.toString(16)}\r\n${body}\r\n0\r\n\r\n` : body,
  ].join("\r\n");
}

/** Lists each response's status and the number in its body, if any. */
function summary(text: string): string[] {
  return text.split(/(?=HTTP\/1\.1 \d{3} )/).map((response) => {
    const status = response.slice(9, 12);
    return `${status} ${response.match(/"text":"(n\d+)"/)?.[1] ?? "-"}`;
  });
}

const app = host<Server, Act, string, null>({
  open: () => Server.start(),
  act: (server, act) => server.raw(
    act.steps.map((step, i) => request(step, i, act)).join(""),
  ),
  observe: () => null,
  close: (server) => server.stop(),
});

export default test<Act, Record<string, never>, { app: typeof app }>({
  id: "pipeline",
  maxSteps: 6,
  concurrency: 3,
  hosts: { app },
  state: () => ({}),
  choices(): Choice<Act>[] {
    return [generated("send", g.object({
      steps: g.array(g.object({
        path: g.element(["/sample", "/blocked", "/nowhere"] as const),
        chunked: g.bool(),
      }), { minLen: 1, maxLen: 5 }),
      last: g.element(["close", "http10"] as const),
    }))];
  },
  act(w, act) {
    w.hosts.app.send(act);
  },
  reply(_w, sent, raw) {
    const expected = sent.action.steps.map((step, i) =>
      step.path === "/nowhere" ? "404 -" : `200 n${i}`,
    );
    expect(summary(raw as string), "answers-in-order").toEqual(expected);
  },
});
