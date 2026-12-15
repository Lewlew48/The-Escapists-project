/* PNJ : detenus et gardiens poses sur les waypoints de la carte.
   Ils suivent la routine (zones nommees) par plus court chemin sur la grille
   de collision ; les gardiens poursuivent le joueur quand l'attention est au
   maximum. */

import { TILE, routineAt } from "./rules.js";

export function bfs(grid, from, to, passable) {
  const height = grid.length;
  const width = grid[0].length;
  const key = (x, y) => y * width + x;
  const start = key(from.x, from.y);
  const goal = key(to.x, to.y);
  const previous = new Int32Array(width * height).fill(-1);
  previous[start] = start;
  const queue = [start];
  for (let head = 0; head < queue.length; head += 1) {
    const current = queue[head];
    if (current === goal) break;
    const cx = current % width;
    const cy = (current - cx) / width;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = cx + dx;
      const ny = cy + dy;
      if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
      const next = key(nx, ny);
      if (previous[next] >= 0 || !passable(nx, ny)) continue;
      previous[next] = current;
      queue.push(next);
    }
  }
  if (previous[goal] < 0) return null;
  const path = [];
  for (let at = goal; at !== start; at = previous[at]) {
    path.push({ x: at % width, y: Math.floor(at / width) });
  }
  return path.reverse();
}

export function tileOf(entity) {
  return { x: Math.floor(entity.x / TILE), y: Math.floor((entity.y - 2) / TILE) };
}

export function randomTileIn(rect, passable) {
  if (!rect) return null;
  for (let tries = 0; tries < 40; tries += 1) {
    const x = Math.floor((rect[0] + Math.random() * (rect[2] - rect[0])) / TILE);
    const y = Math.floor((rect[1] + Math.random() * (rect[3] - rect[1])) / TILE);
    if (passable(x, y)) return { x, y };
  }
  return null;
}

/* Zone visee par un PNJ pendant la routine courante. */
export function npcZone(npc, minutes, zones) {
  const routine = routineAt(minutes);
  if (npc.kind === "guard") {
    const names = Object.keys(zones).filter((name) => zones[name]);
    return zones[names[Math.floor(Math.random() * names.length)]];
  }
  if (routine.key === 1) {
    return zones[npc.cell] || zones.Cells1;
  }
  if (routine.zone && routine.zone !== "job" && zones[routine.zone]) return zones[routine.zone];
  const free = ["Safe1", "Safe2", "Gym", "Canteen"].filter((name) => zones[name]);
  return zones[free[Math.floor(Math.random() * free.length)]];
}

/* Avance le long du chemin ; rend true a l'arrivee. */
export function follow(npc, speed, dt) {
  if (!npc.path || !npc.path.length) return true;
  const next = npc.path[0];
  const tx = next.x * TILE + TILE / 2;
  const ty = next.y * TILE + TILE - 2;
  const dx = tx - npc.x;
  const dy = ty - npc.y;
  const dist = Math.hypot(dx, dy);
  if (Math.abs(dx) > Math.abs(dy)) npc.dir = dx > 0 ? "right" : "left";
  else npc.dir = dy > 0 ? "down" : "up";
  if (dist <= speed * dt) {
    npc.x = tx;
    npc.y = ty;
    npc.path.shift();
  } else {
    npc.x += (dx / dist) * speed * dt;
    npc.y += (dy / dist) * speed * dt;
  }
  npc.step += dt * 6;
  return !npc.path.length;
}

/* Ligne de vue sur la grille (Bresenham). */
export function lineOfSight(grid, a, b) {
  let x0 = a.x;
  let y0 = a.y;
  const dx = Math.abs(b.x - x0);
  const dy = -Math.abs(b.y - y0);
  const sx = x0 < b.x ? 1 : -1;
  const sy = y0 < b.y ? 1 : -1;
  let err = dx + dy;
  while (x0 !== b.x || y0 !== b.y) {
    if ((x0 !== a.x || y0 !== a.y) && grid[y0] && grid[y0][x0]) return false;
    const e2 = 2 * err;
    if (e2 >= dy) { err += dy; x0 += sx; }
    if (e2 <= dx) { err += dx; y0 += sy; }
  }
  return true;
}
