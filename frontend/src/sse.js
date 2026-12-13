// Parser for server-sent events (the format the streaming chat endpoint uses):
//
//   event: delta
//   data: {"text": "Hello"}
//   <blank line>
//
// Network chunks can cut an event in half, so text is buffered until a complete event (ending in a blank
// line) has arrived. Pure logic: unit tested in sse.test.js.
export function createSSEParser(onEvent) {
  let buffer = "";

  function dispatch(block) {
    let event = "message";
    const data = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
      // lines starting with ":" are comments / keep-alives: ignored
    }
    if (!data.length) return;
    try {
      onEvent(event, JSON.parse(data.join("\n")));
    } catch {
      /* malformed event: skip it rather than break the whole stream */
    }
  }

  return {
    push(chunk) {
      buffer += chunk.replace(/\r\n/g, "\n");
      let end;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        dispatch(buffer.slice(0, end));
        buffer = buffer.slice(end + 2);
      }
    },
  };
}
