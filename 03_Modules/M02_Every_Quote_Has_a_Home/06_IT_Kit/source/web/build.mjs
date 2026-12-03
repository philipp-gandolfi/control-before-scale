// Bundles the web component into one ES module that any website can load.
import { build } from "esbuild";

await build({
  entryPoints: ["src/index.ts"],
  bundle: true,
  format: "esm",
  target: "es2020",
  minify: true,
  legalComments: "none",
  outfile: "dist/eq-quote-form.js",
  banner: { js: "/* Every Quote Has a Home · quote form web component 1.0 · prototype with synthetic data */" },
});
