import { copyFile, readFile, readdir, writeFile } from "node:fs/promises";

const frontend = new URL("../", import.meta.url);
const base = new URL("../../", import.meta.url);
const lock = JSON.parse(await readFile(new URL("package-lock.json", frontend), "utf8"));
const notices = [];

const isNotice = (name) => /^(licen[cs]e|notice|copyright)/i.test(name);

for (const [path, metadata] of Object.entries(lock.packages)) {
  if (!path.startsWith("node_modules/") || metadata.dev) continue;
  const directory = new URL(path + "/", frontend);
  const files = [];
  for (const entry of (await readdir(directory, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.isFile() && isNotice(entry.name)) files.push(entry.name);
    if (entry.isDirectory() && entry.name.toLowerCase() === "licenses") {
      const folder = new URL(entry.name + "/", directory);
      for (const child of (await readdir(folder)).sort()) files.push(`${entry.name}/${child}`);
    }
  }
  if (!files.length) throw new Error(`Missing license notice files for ${path}`);
  notices.push(`=== ${path.slice("node_modules/".length)} ${metadata.version} ===`);
  for (const file of files) {
    const contents = await readFile(new URL(file, directory), "utf8");
    notices.push(`--- ${file} ---\n${contents.trimEnd()}`);
  }
}

await writeFile(new URL("dist/third-party-notices.txt", frontend), notices.join("\n\n") + "\n");
for (const file of ["LICENSE", "NOTICE"]) {
  await copyFile(new URL(file, base), new URL(`dist/${file}`, frontend));
}
