// Concept films: a pause/play button on each, no autoplay for people who
// prefer reduced motion, and films pause while scrolled out of view.
// First-party, no tracking, no network requests beyond the films themselves.
(() => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const films = [...document.querySelectorAll(".film-video")];
  const userPaused = new WeakSet();

  const label = (video, button) => {
    button.textContent = video.paused ? "Play" : "Pause";
    button.setAttribute("aria-label", (video.paused ? "Play" : "Pause") + " animation");
  };

  for (const video of films) {
    const button = video.parentElement.querySelector(".film-toggle");
    if (reduce) {
      video.removeAttribute("autoplay");
      video.pause();
      userPaused.add(video);
    }
    if (button) {
      button.hidden = false;
      label(video, button);
      button.addEventListener("click", () => {
        if (video.paused) {
          userPaused.delete(video);
          video.play().catch(() => {});
        } else {
          userPaused.add(video);
          video.pause();
        }
      });
      video.addEventListener("play", () => label(video, button));
      video.addEventListener("pause", () => label(video, button));
    }
  }

  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) {
        if (!isIntersecting) target.pause();
        else if (!userPaused.has(target)) target.play().catch(() => {});
      }
    }, { threshold: 0.15 });
    films.forEach((v) => io.observe(v));
  }
})();
