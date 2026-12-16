// Ask the local server for something. Errors carry its plain-language explanation. A file is sent as it is.
export async function ask(method, path, body, signal) {
  let answer;
  const file = body instanceof Blob;
  try {
    answer = await fetch(`/api/${path}`, {
      method, signal, headers: body && { "content-type": file ? "application/octet-stream" : "application/json" },
      body: file ? body : body && JSON.stringify(body),
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("The server has stopped. Start it again, then reload this page.");
  }
  if (!answer.ok) {
    const { detail } = await answer.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : `The server couldn't do that (error ${answer.status}).`);
  }
  return answer.headers.get("content-type").includes("json") ? answer.json() : answer.arrayBuffer();
}
