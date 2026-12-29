// Load Mermaid with the ELK layout, which its default build does not contain.
// Material uses window.mermaid when it exists instead of loading its own copy.
import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
import elkLayouts from "https://cdn.jsdelivr.net/npm/@mermaid-js/layout-elk@0/dist/mermaid-layout-elk.esm.min.mjs";

mermaid.registerLayoutLoaders(elkLayouts);

// Boxes and groups have round corners.
// "class A,B same" gives small boxes the same width, whatever their text is, and "wide" the large ones.
const BOXES = `
    .node rect, .cluster rect, rect.actor { rx: 8px; ry: 8px; }
    .same .nodeLabel { display: inline-block; min-width: 7em; }
    .wide .nodeLabel { display: inline-block; min-width: 12em; }`;
// Material calls initialize() with its own style, so this is added to every call.
const initialize = mermaid.initialize;
mermaid.initialize = (options = {}) => initialize({ ...options, themeCSS: (options.themeCSS ?? "") + BOXES });

window.mermaid = mermaid;
