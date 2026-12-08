// Gallery wall: 25 crystals at a time (five rows of five), 25 more as you
// scroll, a colour filter and a full-size viewer. Without this script the
// whole wall shows and thumbnails link straight to the full image or video.
//
// Video tiles (li.video) play a short silent loop: on hover with a mouse, or
// while mostly on screen on a touch screen. Not with reduced motion or Data
// Saver. The viewer plays the full clip, muted, with controls.
document.addEventListener("DOMContentLoaded", () => {
  const PAGE = 25;
  const wall = document.getElementById("wall");
  const shown = document.getElementById("shown");
  const more = document.getElementById("more");
  const buttons = [...document.querySelectorAll(".filters button")];
  const viewer = document.getElementById("viewer");
  const img = document.getElementById("viewer-img");
  const cat = document.getElementById("viewer-cat");
  const year = document.getElementById("viewer-year");
  const video = document.getElementById("viewer-video");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches || navigator.connection?.saveData === true;
  let matching = []; // <li> elements that pass the colour filter
  let visible = []; // their links, in order, for the viewer
  let limit = PAGE; // how many of them are on the wall so far
  let at = -1;

  const items = [...wall.querySelectorAll("li")];

  function render() {
    const on = new Set(matching.slice(0, limit));
    for (const li of items) li.hidden = !on.has(li);
    more.hidden = limit >= matching.length;
  }

  function applyFilter(colour) {
    matching = items.filter((li) => colour === "all" || li.dataset.colour === colour || (colour === "video" && li.classList.contains("video")));
    visible = matching.map((li) => li.querySelector("a"));
    limit = PAGE;
    render();
    for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.colour === colour));
    const label = colour === "video" ? (visible.length === 1 ? "video" : "videos") : colour;
    shown.textContent = colour === "all" ? "" : `· ${visible.length.toLocaleString()} ${label}`;
  }

  for (const b of buttons) b.addEventListener("click", () => applyFilter(b.dataset.colour));
  applyFilter("all");

  // Load the next 25 when the bottom of the wall comes near the screen.
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && limit < matching.length) {
      limit += PAGE;
      render();
      // Watch again, so a tall screen that still shows the bottom keeps loading.
      io.unobserve(more);
      io.observe(more);
    }
  }, { rootMargin: "0px 0px 600px 0px" });
  io.observe(more);

  function open(i) {
    at = (i + visible.length) % visible.length;
    // Arrowing past the loaded crystals in the viewer loads them on the wall too.
    if (at >= limit) {
      limit = Math.ceil((at + 1) / PAGE) * PAGE;
      render();
    }
    const a = visible[at];
    const isVideo = Boolean(a.dataset.loop);
    img.hidden = isVideo;
    video.hidden = !isVideo;
    if (isVideo) {
      img.removeAttribute("src");
      video.poster = a.dataset.poster;
      video.width = +a.dataset.w;
      video.height = +a.dataset.h;
      video.setAttribute("aria-label", a.querySelector("img").alt);
      video.src = a.href;
      video.play().catch(() => {});
    } else {
      stopViewerVideo();
      img.src = a.href;
      img.width = +a.dataset.w;
      img.height = +a.dataset.h;
      img.alt = a.querySelector("img").alt;
    }
    cat.textContent = a.dataset.id;
    year.textContent = `· ${a.dataset.year}`;
    if (!viewer.open) viewer.showModal();
    // Warm the neighbours so arrowing feels instant.
    for (const d of [1, -1]) {
      const n = visible[(at + d + visible.length) % visible.length];
      new Image().src = n.dataset.poster || n.href;
    }
  }

  function stopViewerVideo() {
    video.pause();
    video.removeAttribute("src");
    video.load();
  }

  wall.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    open(visible.indexOf(a));
  });

  document.getElementById("viewer-prev").addEventListener("click", () => open(at - 1));
  document.getElementById("viewer-next").addEventListener("click", () => open(at + 1));
  function closeViewer() {
    stopViewerVideo(); // at once; the close event below follows a moment later (and covers Esc)
    viewer.close();
  }
  document.getElementById("viewer-close").addEventListener("click", closeViewer);
  viewer.addEventListener("click", (e) => { if (e.target === viewer) closeViewer(); });
  viewer.addEventListener("close", () => {
    stopViewerVideo();
    if (visible[at]) visible[at].focus();
  });
  document.addEventListener("keydown", (e) => {
    if (!viewer.open) return;
    if (e.key === "ArrowRight") open(at + 1);
    if (e.key === "ArrowLeft") open(at - 1);
  });

  // Wall loops for video tiles.
  function startLoop(a) {
    if (still || a.querySelector("video")) return;
    const v = document.createElement("video");
    v.muted = true;
    v.loop = true;
    v.playsInline = true;
    v.setAttribute("aria-hidden", "true");
    v.src = a.dataset.loop;
    v.addEventListener("playing", () => v.classList.add("on"));
    a.append(v);
    v.play().catch(() => {});
  }
  function stopLoop(a) {
    const v = a.querySelector("video");
    if (!v) return;
    v.pause();
    v.remove();
  }
  const loops = [...wall.querySelectorAll("li.video a")];
  if (matchMedia("(hover: hover)").matches) {
    for (const a of loops) {
      a.addEventListener("pointerenter", () => startLoop(a));
      a.addEventListener("pointerleave", () => stopLoop(a));
    }
  } else {
    const onScreen = new IntersectionObserver((entries) => {
      for (const e of entries) (e.isIntersecting ? startLoop : stopLoop)(e.target);
    }, { threshold: 0.75 });
    for (const a of loops) onScreen.observe(a);
  }

  // Swipe between crystals on phones.
  let x0 = null;
  viewer.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; }, { passive: true });
  viewer.addEventListener("touchend", (e) => {
    if (x0 === null) return;
    const dx = e.changedTouches[0].clientX - x0;
    if (Math.abs(dx) > 50) open(at + (dx < 0 ? 1 : -1));
    x0 = null;
  });
});
