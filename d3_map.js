// The Locations page map: a D3 Robinson projection, mounted as a Streamlit
// component. It stays mounted across reruns, so the zoom is kept when a setting
// changes. The page sends {features, dots, labels, legend, height}.
import * as d3 from "https://cdn.jsdelivr.net/npm/d3@7/+esm";
import { geoRobinson } from "https://cdn.jsdelivr.net/npm/d3-geo-projection@4/+esm";
import { feature } from "https://cdn.jsdelivr.net/npm/topojson-client@3/+esm";

const BASE_WIDTH = 1150;   // the map width the label sizes were chosen for
const MAX_ZOOM = 800;     // enough to fill the view with a single town
const MAX_LABEL = 24;      // names grow with the map up to this many pixels

// The background: all land as one plain shape, so unplayed places have no borders
let landPromise;
const loadLand = () => landPromise ??=
  d3.json("https://cdn.jsdelivr.net/npm/world-atlas@2/land-50m.json")
    .then(world => feature(world, world.objects.land))
    .catch(() => { landPromise = undefined; return null; });

// D3 reads rings on the sphere, so one wound the GeoJSON standard way means
// "everything outside it". Outer rings must cover less than half the globe
// and holes more.
function rewind(geometry) {
  const fix = rings => rings.forEach((ring, i) => {
    const area = d3.geoArea({ type: "Polygon", coordinates: [ring] });
    if ((area > 2 * Math.PI) !== (i > 0)) ring.reverse();
  });
  if (geometry.type === "Polygon") fix(geometry.coordinates);
  else if (geometry.type === "MultiPolygon") geometry.coordinates.forEach(fix);
  else if (geometry.type === "GeometryCollection") geometry.geometries.forEach(rewind);
}

const rgba = c => `rgba(${c[0]},${c[1]},${c[2]},${c[3] / 255})`;

function build(root) {
  const box = d3.select(root);
  const svg = box.select("svg");
  const defs = svg.append("defs");
  const world = svg.append("g");
  const layers = {};
  for (const name of ["sphere", "graticule", "land", "areas", "bands", "dots", "names"])
    layers[name] = world.append("g").attr("class", name);
  const state = { box, svg, defs, world, layers, tip: box.select(".tip"), data: null, width: 0 };

  state.zoom = d3.zoom().scaleExtent([1, MAX_ZOOM]).on("zoom", event => {
    world.attr("transform", event.transform);
    rescale(state, event.transform.k);
  });
  svg.call(state.zoom).on("dblclick.zoom", null)
    .on("dblclick", () => reset(state));
  box.select(".in").on("click", () => svg.transition().call(state.zoom.scaleBy, 1.6));
  box.select(".out").on("click", () => svg.transition().call(state.zoom.scaleBy, 1 / 1.6));
  box.select(".home").on("click", () => reset(state));
  return state;
}

const reset = state => state.svg.transition().duration(600)
  .call(state.zoom.transform, d3.zoomIdentity);

const BORDER = 2.5;      // border width in screen pixels
const DASH = 6;          // length in screen pixels of each colour along a border

// Each area's border is drawn just inside its edge, so neighbours don't paint
// over each other: solid for one language, alternating colours for several.
// It is a stroke clipped to its own shape, so only the inner half shows.
function borders(state, features, path) {
  const bordered = features.map((f, i) => ({ f, i })).filter(d => d.f.properties.bands?.length);

  state.defs.selectAll("path").data(bordered).join("path")
    .attr("id", d => `shape-${d.i}`)
    .attr("vector-effect", "non-scaling-stroke")
    .attr("d", d => path(d.f));
  state.defs.selectAll("clipPath").data(bordered).join("clipPath")
    .attr("id", d => `clip-${d.i}`)
    .selectAll("use").data(d => [d]).join("use")
    .attr("href", d => `#shape-${d.i}`);

  state.layers.bands.selectAll("g").data(bordered).join("g")
    .attr("clip-path", d => `url(#clip-${d.i})`)
    .selectAll("use")
    .data(d => d.f.properties.bands.map((colour, n, all) =>
      ({ i: d.i, colour, n, of: all.length, w: d.f.properties.bandWidth ?? BORDER })))
    .join("use")
    .attr("href", d => `#shape-${d.i}`)
    .attr("stroke", d => d.colour)
    .attr("stroke-dasharray", d => d.of > 1 ? `${DASH} ${DASH * (d.of - 1)}` : null)
    .attr("stroke-dashoffset", d => -DASH * d.n);
}

// Dims whatever uses none of `names`; with no names, everything shows again
function highlight(state, names) {
  const fade = d => !names || d?.within?.some(n => names.includes(n)) ? null : 0.18;
  const { areas, bands, dots, names: labels } = state.layers;
  areas.selectAll("path").style("opacity", f => fade(f.properties));
  bands.selectAll("g").style("opacity", d => fade(d.f.properties));
  dots.selectAll("circle").style("opacity", fade);
  labels.selectAll("text").style("opacity", fade);
}

// Hovering a language in the page's tree (language_tree.js) highlights it here too
function followTree(state) {
  const listen = event => {
    if (!state.box.node().isConnected) return window.removeEventListener("loc-language-hover", listen);
    highlight(state, event.detail ? [event.detail] : null);
  };
  window.addEventListener("loc-language-hover", listen);
}

// Dots and names are sized in screen pixels, so undo the zoom on them
function rescale(state, k) {
  const fit = state.width / BASE_WIDTH;
  // Half of each stroke is clipped away, hence twice the width
  state.layers.bands.selectAll("use").attr("stroke-width", d => 2 * d.w);
  // A dot's border is a ring around it, dashed the same way
  state.layers.dots.selectAll("circle")
    .attr("r", d => (d.of ? 4 + BORDER / 2 : 4) / k)
    .attr("stroke-width", d => (d.of ? BORDER : d.width) / k)
    .attr("stroke-dasharray", d => {
      if (!(d.of > 1)) return null;
      const dash = 2 * Math.PI * (4 + BORDER / 2) / k / (2 * d.of);
      return `${dash} ${dash * (d.of - 1)}`;
    })
    .attr("stroke-dashoffset", d => d.of > 1 ? -d.n * 2 * Math.PI * (4 + BORDER / 2) / k / (2 * d.of) : null);
  state.layers.names.selectAll("text")
    .attr("font-size", d => Math.min(d.size * fit * k, MAX_LABEL) / k)
    .attr("stroke-width", 3 / k);
}

function hover(state, selection) {
  selection
    .on("pointermove", (event, d) => {
      const [x, y] = d3.pointer(event, state.box.node());
      const tip = state.tip.style("display", "block").html(d.properties?.tip ?? d.tip);
      const { offsetWidth: w, offsetHeight: h } = tip.node();
      const left = x + 14 + w > state.width ? x - 14 - w : x + 14;
      const top = Math.max(0, Math.min(y + 14, state.data.height - h));
      tip.style("left", `${Math.max(0, left)}px`).style("top", `${top}px`);
    })
    .on("pointerenter.hot", function () {
      d3.select(this).classed("hot", true).raise();
    })
    .on("pointerleave.hot", function () {
      d3.select(this).classed("hot", false);
    })
    .on("pointerenter", (event, d) => {
      const langs = d.properties?.langs ?? d.langs;
      if (langs) highlight(state, langs);
    })
    .on("pointerleave", () => {
      state.tip.style("display", "none");
      highlight(state, null);
    });
}

async function draw(state) {
  const { data, layers } = state;
  state.width = state.box.node().clientWidth;
  if (!data || !state.width) return;
  const { width } = state, height = data.height;
  state.svg.attr("width", width).attr("height", height);
  state.zoom.extent([[0, 0], [width, height]]).translateExtent([[0, 0], [width, height]]);

  const projection = geoRobinson().fitExtent([[0, 0], [width, height]], { type: "Sphere" });
  const path = d3.geoPath(projection);

  layers.sphere.selectAll("path").data([{ type: "Sphere" }]).join("path").attr("d", path);
  layers.graticule.selectAll("path").data([d3.geoGraticule10()]).join("path").attr("d", path);

  // Countries can be clicked to fill the view
  layers.areas.selectAll("path").data(data.features).join("path")
    .attr("d", path)
    .attr("fill", d => rgba(d.properties.fill))
    .attr("stroke", d => rgba(d.properties.line))
    .attr("stroke-width", d => d.properties.width)
    .on("click", (event, d) => {
      // The clicked piece only, so France doesn't zoom out to French Guiana
      const g = d.geometry;
      const parts = g.type === "MultiPolygon"
        ? g.coordinates.map(c => ({ type: "Polygon", coordinates: c })) : [g];
      const at = projection.invert(d3.pointer(event, state.world.node()));
      // A click on a border or a coast can land just outside every piece, so
      // then take the biggest one whose box is under the pointer
      const [px, py] = d3.pointer(event, state.world.node());
      const under = p => {
        const [[left, top], [right, bottom]] = path.bounds(p);
        return px >= left - 3 && px <= right + 3 && py >= top - 3 && py <= bottom + 3;
      };
      const part = (at && parts.length > 1 && (parts.find(p => d3.geoContains(p, at))
        || d3.greatest(parts.filter(under), p => path.area(p)))) || d;
      const [[x0, y0], [x1, y1]] = path.bounds(part);
      const k = Math.min(MAX_ZOOM, 0.8 / Math.max((x1 - x0) / width, (y1 - y0) / height));
      state.svg.transition().duration(600).call(state.zoom.transform, d3.zoomIdentity
        .translate(width / 2, height / 2).scale(Math.max(1, k))
        .translate(-(x0 + x1) / 2, -(y0 + y1) / 2));
    })
    .call(s => hover(state, s));

  borders(state, data.features, path);

  const circles = data.dots.flatMap(d => [d, ...(d.bands ?? []).map((colour, n, all) =>
    ({ ...d, n, of: all.length, fill: [0, 0, 0, 0], line: null, colour }))]);
  layers.dots.selectAll("circle").data(circles).join("circle")
    .attr("cx", d => projection(d.position)[0])
    .attr("cy", d => projection(d.position)[1])
    .attr("fill", d => rgba(d.fill))
    .attr("stroke", d => d.line ? rgba(d.line) : d.colour)
    .call(s => hover(state, s));

  layers.names.selectAll("text").data(data.labels).join("text")
    .attr("transform", d => `translate(${projection(d.position)})`)
    .each(function (d) {
      const rows = d.text.split("\n");
      d3.select(this).selectAll("tspan").data(rows).join("tspan")
        .attr("x", 0)
        .attr("dy", (_, i) => i ? "1.1em" : `${0.35 - (rows.length - 1) * 0.55}em`)
        .text(row => row);
    });

  rescale(state, d3.zoomTransform(state.svg.node()).k);
  state.box.select(".legend").html(data.legend);
  highlight(state, null);

  const land = await loadLand();
  layers.land.selectAll("path").data(land ? [land] : []).join("path").attr("d", path);
}

export default function ({ data, parentElement }) {
  const root = parentElement.querySelector(".d3map");
  let state = root.__map;
  if (!state) {
    state = root.__map = build(root);
    followTree(state);
    new ResizeObserver(() => {
      if (root.clientWidth !== state.width) draw(state);
    }).observe(root);
  }
  data.features.forEach(f => rewind(f.geometry));
  state.data = data;
  state.tip.style("display", "none");
  draw(state);
}
