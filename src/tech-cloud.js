// 3D icon cloud (inspired by Magic UI's Icon Cloud), vanilla JS.
// Normal mode: auto-rotates, drag to spin. GIF mode (#frame=N&of=M): renders one still frame of a seamless loop.
(() => {
  const ICONS = [
    ['pytorch', 'PyTorch'], ['python', 'Python'], ['r', 'R'], ['numpy', 'NumPy'],
    ['polars', 'Polars'], ['tableau', 'Tableau'], ['airflow', 'Apache Airflow'], ['github', 'GitHub'],
    ['aws', 'AWS'], ['docker', 'Docker'], ['database', 'Databases'],
  ];
  const TILT = 0.38;        // fixed X tilt so the sphere reads as 3D
  const SPEED = 0.006;      // auto-rotation (rad/frame)
  const SIZE = 0.62;        // sphere radius relative to half the cloud box: lower = more compact

  const cloud = document.getElementById('cloud');
  if (!cloud) return;
  const base = cloud.dataset.icons || 'icons/';
  const n = ICONS.length, golden = Math.PI * (3 - Math.sqrt(5));
  const items = ICONS.map(([file, name], i) => {
    const el = document.createElement('div');
    el.className = 'icon';
    el.title = name;
    el.innerHTML = `<img src="${base}${file}.svg" alt="${name}" />`;
    cloud.appendChild(el);
    const y = 1 - (i / (n - 1)) * 2, r = Math.sqrt(1 - y * y), t = golden * i; // Fibonacci sphere
    return { el, x: Math.cos(t) * r, y, z: Math.sin(t) * r };
  });

  let R = 100;
  const resize = () => { R = (Math.min(cloud.clientWidth, cloud.clientHeight) / 2) * SIZE; };
  addEventListener('resize', resize); resize();

  const render = (rx, ry) => {
    const cx = Math.cos(rx), sx = Math.sin(rx), cy = Math.cos(ry), sy = Math.sin(ry);
    for (const p of items) {
      const x1 = p.x * cy + p.z * sy, z1 = -p.x * sy + p.z * cy;
      const y2 = p.y * cx - z1 * sx, z2 = p.y * sx + z1 * cx;
      const d = (z2 + 1) / 2; // 0 back .. 1 front
      p.el.style.transform = `translate3d(${(x1 * R).toFixed(2)}px, ${(y2 * R).toFixed(2)}px, 0) scale(${(0.6 + d * 0.5).toFixed(3)})`;
      p.el.style.opacity = (0.25 + d * 0.75).toFixed(3);
      p.el.style.zIndex = Math.round(d * 100);
    }
  };

  const gif = location.hash.match(/frame=(\d+)&of=(\d+)/);
  if (gif) { render(TILT, (2 * Math.PI * +gif[1]) / +gif[2]); return; }

  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let rx = TILT, ry = 0, vx = 0, vy = still ? 0 : SPEED, drag = null;
  cloud.addEventListener('pointerdown', e => { drag = { x: e.clientX, y: e.clientY }; cloud.setPointerCapture(e.pointerId); });
  cloud.addEventListener('pointermove', e => {
    if (!drag) return;
    vy = (e.clientX - drag.x) * 0.003; vx = -(e.clientY - drag.y) * 0.003;
    drag = { x: e.clientX, y: e.clientY };
  });
  const release = () => { drag = null; };
  cloud.addEventListener('pointerup', release); cloud.addEventListener('pointercancel', release);
  const frame = () => {
    if (!drag) { vx *= 0.94; vy += ((still ? 0 : SPEED) - vy) * 0.03; rx += (TILT - rx) * 0.02; }
    rx += vx; ry += vy;
    render(rx, ry);
    requestAnimationFrame(frame);
  };
  frame();
})();
