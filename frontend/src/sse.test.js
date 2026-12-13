import assert from "node:assert/strict";
import { test } from "node:test";
import { createSSEParser } from "./sse.js";

function collect() {
  const events = [];
  return { events, parser: createSSEParser((name, data) => events.push([name, data])) };
}

test("parses complete events", () => {
  const { events, parser } = collect();
  parser.push('event: delta\ndata: {"text":"Hi"}\n\nevent: final\ndata: {"answer":"Hi"}\n\n');
  assert.deepEqual(events, [["delta", { text: "Hi" }], ["final", { answer: "Hi" }]]);
});

test("an event split across network chunks is reassembled", () => {
  const { events, parser } = collect();
  parser.push('event: del');
  parser.push('ta\ndata: {"te');
  assert.equal(events.length, 0); // nothing complete yet
  parser.push('xt":"Hello"}\n');
  assert.equal(events.length, 0);
  parser.push("\n");
  assert.deepEqual(events, [["delta", { text: "Hello" }]]);
});

test("Windows line endings work", () => {
  const { events, parser } = collect();
  parser.push('event: status\r\ndata: {"message":"Searching"}\r\n\r\n');
  assert.deepEqual(events, [["status", { message: "Searching" }]]);
});

test("Hindi, emoji and quotes survive", () => {
  const { events, parser } = collect();
  parser.push(`event: delta\ndata: ${JSON.stringify({ text: 'डेडलॉक "क्या" है? 😊' })}\n\n`);
  assert.equal(events[0][1].text, 'डेडलॉक "क्या" है? 😊');
});

test("comments and keep-alive lines are ignored", () => {
  const { events, parser } = collect();
  parser.push(': keep-alive\n\nevent: delta\ndata: {"text":"x"}\n\n');
  assert.deepEqual(events, [["delta", { text: "x" }]]);
});

test("a malformed event is skipped and later events still arrive", () => {
  const { events, parser } = collect();
  parser.push("event: delta\ndata: {not json}\n\nevent: delta\ndata: {\"text\":\"ok\"}\n\n");
  assert.deepEqual(events, [["delta", { text: "ok" }]]);
});

test("events without an event name default to 'message'", () => {
  const { events, parser } = collect();
  parser.push('data: {"a":1}\n\n');
  assert.deepEqual(events, [["message", { a: 1 }]]);
});
