const slides = [...document.querySelectorAll("main section")];
const prev = document.querySelector("#prev");
const next = document.querySelector("#next");
const fullscreen = document.querySelector("#fullscreen");
const detail = document.querySelector("#detail");
const total = slides.length;
document.querySelector(".progress span:last-child").textContent = String(total).padStart(2, "0");
let index;

function showSlide() {
  const target = Math.max(0, slides.findIndex(slide => `#${slide.id}` === location.hash));
  if (index === target) return;
  if (detail.open) detail.close();
  document.querySelectorAll("video").forEach(video => video.pause());
  index = target;
  slides.forEach((slide, i) => slide.hidden = i !== index);
  const slide = slides[index];
  document.title = slide.querySelector("h1").textContent;
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    slide.querySelectorAll("video").forEach(video => {
      video.muted = true;
      video.play().catch(error => {
        // Native controls remain available if the browser blocks autoplay.
        if (!["AbortError", "NotAllowedError"].includes(error.name)) console.error(error);
      });
    });
  }
  document.querySelector("#current").textContent = String(index + 1).padStart(2, "0");
  document.body.style.setProperty("--position", `${(index+1)/total*100}%`);
  prev.disabled = index === 0;
  next.disabled = index === slides.length - 1;
  window.scrollTo(0, 0);
}

function go(i) {
  if (!slides[i] || i === index) return;
  history.pushState(null, "", `#${slides[i].id}`);
  showSlide();
}

function toggleFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen();
}

prev.onclick = () => go(index-1);
next.onclick = () => go(index+1);
fullscreen.hidden = !document.fullscreenEnabled;
fullscreen.onclick = toggleFullscreen;
document.querySelectorAll(".stills button").forEach(button => {
  button.onclick = () => {
    const image = button.querySelector("img");
    const enlarged = detail.querySelector("img");
    enlarged.src = image.src;
    enlarged.alt = image.alt;
    detail.showModal();
  };
});
detail.onclick = () => detail.close();
window.addEventListener("hashchange", showSlide);
window.addEventListener("keydown", event => {
  if (detail.open) return;
  if (event.altKey || event.metaKey || event.ctrlKey || event.target.matches("input")) return;
  if (event.target.matches("video") && (event.key === " " || document.fullscreenElement === event.target)) return;
  if (event.key === " " && event.target.matches("button")) return;
  switch (event.key) {
    case "ArrowRight": case "PageDown": case " ": go(index+1); break;
    case "ArrowLeft": case "PageUp": go(index-1); break;
    case "Home": go(0); break;
    case "End": go(slides.length-1); break;
    case "f": case "F": toggleFullscreen(); break;
    default: return;
  }
  event.preventDefault();
});

showSlide();
