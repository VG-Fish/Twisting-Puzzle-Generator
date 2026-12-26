export function pinnedPreview($, request) {
  const dialog = $("pinned"), slider = $("pinned-angle"), loading = $("pinned-loading");
  let viewer, pending;

  function twist(degrees) {
    slider.value = degrees;
    $("pinned-degrees").textContent = `${degrees}°`;
    viewer.set({ twist: degrees });
  }

  slider.addEventListener("input", () => twist(Number(slider.value)));
  $("hinges").addEventListener("click", () => viewer.fromBehind());
  for (const [id, degrees] of [["pinned-a", 0], ["pinned-b", 90]]) {
    $(id).addEventListener("click", () => { twist(degrees); viewer.front(); });
  }

  return async function showPins() {
    dialog.showModal();
    if (viewer || pending) return;
    pending = true;
    loading.textContent = "Loading the hinges and pins…";
    try {
      const [{ Viewer }, bytes] = await Promise.all([import("./viewer.js"), request()]);
      const preview = new Viewer($("pinned-board"));
      await preview.show(bytes);
      preview.room.back.set("#f1f3f2"); // the page's --surface, in place of the editor's green mat
      preview.room.lines.set("#78837f");
      viewer = preview;
      twist(45);
      viewer.fromBehind();
      loading.hidden = true;
      $("pinned-controls").hidden = false;
    } catch (error) {
      loading.textContent = error.message;
    } finally {
      pending = false;
    }
  };
}
