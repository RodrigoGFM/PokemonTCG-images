// Sube externas/pokemon-card/** a R2 (deckndex-media/externas/...) con wrangler, en paralelo.
// Uso: node subir_r2.mjs <wrangler.js> <carpeta externas> <log de subidas> [paralelos]
// Reanudable: salta lo que ya figura en el log.
import { spawn } from "node:child_process";
import { readdirSync, existsSync, readFileSync, appendFileSync } from "node:fs";
import { join, relative } from "node:path";

const [wrangler, raiz, log, par = "12"] = process.argv.slice(2);
const hechos = new Set(existsSync(log) ? readFileSync(log, "utf8").split("\n").filter(Boolean) : []);

function listar(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? listar(join(dir, e.name)) : [join(dir, e.name)]);
}
const todos = listar(join(raiz, "pokemon-card")).map((f) => relative(raiz, f).replaceAll("\\", "/"));
const pendientes = todos.filter((r) => !hechos.has(r));
console.log(`total ${todos.length}, ya subidos ${todos.length - pendientes.length}, faltan ${pendientes.length}`);

let i = 0, ok = 0, fallas = 0;
function subir(rel, intento = 1) {
  return new Promise((res) => {
    const p = spawn(process.execPath, [wrangler, "r2", "object", "put", `deckndex-media/externas/${rel}`,
      "--file", join(raiz, rel), "--remote", "--ct", "image/webp", "--cc", "public, max-age=86400"],
      { stdio: ["ignore", "ignore", "pipe"] });
    let err = "";
    p.stderr.on("data", (d) => (err += d));
    p.on("close", async (code) => {
      if (code === 0) { appendFileSync(log, rel + "\n"); ok++; return res(); }
      if (intento < 3) return res(await subir(rel, intento + 1));
      fallas++; console.error(`FALLA ${rel}: ${err.trim().split("\n").pop()}`); res();
    });
  });
}
async function trabajador() {
  while (i < pendientes.length) {
    await subir(pendientes[i++]);
    if ((ok + fallas) % 200 === 0) console.log(`${ok + fallas}/${pendientes.length} (fallas ${fallas})`);
  }
}
await Promise.all(Array.from({ length: Number(par) }, trabajador));
console.log(`listo: ${ok} subidos, ${fallas} fallas`);
