/** Values come back as they were sent, on both kinds of route. */
import {
  expect, g, generated, host, test, type Choice,
} from "@anomaly/tear/mbt";
import { Server, type Reply } from "./server";

/** Numbers are kept as JSON text, since TypeScript would round them. */
interface Act {
  path: string;
  text: string;
  signed: string;
  unsigned: string;
  real: string;
  maybe: boolean | null;
  list: number[];
}

function body(act: Act): string {
  return `{"text":${JSON.stringify(act.text)},"signed":${act.signed},`
    + `"unsigned":${act.unsigned},"real":${act.real},`
    + `"maybe":${act.maybe},"list":${JSON.stringify(act.list)}}`;
}

const app = host<Server, Act, Reply, null>({
  open: () => Server.start(),
  act: (server, act) => server.call("POST", act.path, body(act)),
  observe: () => null,
  close: (server) => server.stop(),
});

export default test<Act, Record<string, never>, { app: typeof app }>({
  id: "sample",
  maxSteps: 10,
  concurrency: 3,
  hosts: { app },
  state: () => ({}),
  choices(): Choice<Act>[] {
    return [generated("send", g.object({
      path: g.element(["/sample", "/blocked"]),
      // No U+2028: Tear 0.4.0 cannot pass it to its host.
      text: g.oneOf(
        g.string({ charset: "ascii", maxLen: 6 }),
        g.element(["", "\0", "\"\\/", "\u007f", "é", "😀", "\uffff"]),
      ),
      signed: g.element([
        "0", "-1", "9007199254740993", "9223372036854775807",
        "-9223372036854775808",
      ]),
      unsigned: g.element(["0", "9223372036854775808",
        "18446744073709551615"]),
      real: g.element([
        "0.0", "-0.0", "0.1", "1e2", "1e300", "5e-324",
        "1.7976931348623157e308", "123456789012345680.0", "3",
      ]),
      maybe: g.option(g.bool()),
      list: g.array(g.int(-3, 3), { maxLen: 3 }),
    }))];
  },
  act(w, act) {
    w.hosts.app.send(act);
  },
  reply(_w, sent, raw) {
    const act = sent.action;
    const { status, text, json } = raw as Reply;
    expect(status, "status").toEqual(200);
    const got = json as Record<string, unknown>;
    expect(got.text, "text").toEqual(act.text);
    expect(got.maybe, "maybe").toEqual(act.maybe);
    expect(got.list, "list").toEqual(act.list);
    expect(got.real, "real").toEqual(Number(act.real));
    for (const key of ["signed", "unsigned"] as const) {
      const digits = text.match(new RegExp(`"${key}":(-?\\d+)`))?.[1];
      expect(digits, key).toEqual(act[key]);
    }
  },
});
