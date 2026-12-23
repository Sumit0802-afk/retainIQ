/** Turns a chart into a PNG in the browser, in the colours of the current theme. */

interface ImageOptions {
  title: string;
  name: string;
  /** Drawn instead when the card holds no chart, for example while its table is open. */
  table: { columns: string[]; rows: (string | number)[][] };
}

const SCALE = 2;
const PADDING = 24;
const EDGE = 14;
const ROW = 26;

const loadImage = (source: string) =>
  new Promise<HTMLImageElement>((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("The chart couldn't be drawn."));
    image.src = source;
  });

/** An image can't read the page's CSS variables, so their values are written in. */
async function drawable(svg: SVGSVGElement, color: (name: string) => string, font: string) {
  const { width, height } = svg.getBoundingClientRect();
  const copy = svg.cloneNode(true) as SVGSVGElement;
  copy.querySelectorAll(".recharts-brush, .recharts-tooltip-cursor, .recharts-active-dot").forEach((part) => part.remove());
  copy.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  // Axis labels can reach past the edge of a chart. The page shows them, but an image would cut them off.
  copy.setAttribute("viewBox", `${-EDGE} 0 ${width + 2 * EDGE} ${height}`);
  copy.setAttribute("width", String(width + 2 * EDGE));
  copy.setAttribute("height", String(height));
  copy.setAttribute("font-family", font);
  const text = new XMLSerializer().serializeToString(copy).replace(/var\((--[\w-]+)\)/g, (_, name: string) => color(name));
  return { image: await loadImage(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(text)}`), width: width + 2 * EDGE, height };
}

export async function downloadChartImage(card: HTMLElement, { title, name, table }: ImageOptions) {
  const styles = getComputedStyle(document.documentElement);
  const color = (variable: string) => styles.getPropertyValue(variable).trim();
  const font = getComputedStyle(document.body).fontFamily;
  const charts = await Promise.all([...card.querySelectorAll<SVGSVGElement>("svg.recharts-surface")].map((svg) => drawable(svg, color, font)));
  const legend = [...card.querySelectorAll<HTMLElement>("[data-legend]")].map((item) => ({
    text: item.innerText.replace(/\s+/g, " ").trim(),
    color: item.dataset.legend!.replace(/var\((--[\w-]+)\)/, (_, variable: string) => color(variable)),
  }));

  const width = Math.max(420, card.clientWidth + 2 * EDGE, table.columns.length * 90) + PADDING;
  const canvas = document.createElement("canvas");
  const pen = canvas.getContext("2d")!;
  const setFont = (size: number, weight = 400) => { pen.font = `${weight} ${size}px ${font}`; };

  // Legend entries wrap, so their places are worked out before the height is known.
  setFont(14);
  let x = PADDING;
  let line = 0;
  const places = legend.map((item) => {
    const size = pen.measureText(item.text).width + 34;
    if (x > PADDING && x + size > width - PADDING) { x = PADDING; line += 1; }
    const place = { x, line };
    x += size;
    return place;
  });
  const legendHeight = legend.length ? (line + 1) * 22 + 8 : 0;
  const bodyHeight = charts.length ? charts.reduce((height, chart) => height + chart.height + 12, 0) : (table.rows.length + 1) * ROW;
  const height = PADDING + 30 + legendHeight + bodyHeight + PADDING;

  canvas.width = width * SCALE;
  canvas.height = height * SCALE;
  pen.scale(SCALE, SCALE);
  pen.fillStyle = color("--card");
  pen.fillRect(0, 0, width, height);
  pen.textBaseline = "middle";
  setFont(18, 600);
  pen.fillStyle = color("--foreground");
  pen.fillText(title, PADDING, PADDING + 8);

  let top = PADDING + 30;
  setFont(14);
  legend.forEach((item, i) => {
    const y = top + places[i].line * 22 + 8;
    pen.fillStyle = item.color;
    pen.fillRect(places[i].x, y - 5, 10, 10);
    pen.fillStyle = color("--muted-foreground");
    pen.fillText(item.text, places[i].x + 16, y);
  });
  top += legendHeight;

  if (charts.length) {
    for (const chart of charts) {
      pen.drawImage(chart.image, (width - chart.width) / 2, top, chart.width, chart.height);
      top += chart.height + 12;
    }
  } else {
    const step = (width - 2 * PADDING) / table.columns.length;
    [table.columns, ...table.rows].forEach((row, r) => {
      const y = top + r * ROW + ROW / 2;
      setFont(13, r ? 400 : 600);
      row.forEach((cell, c) => {
        pen.fillStyle = color(r ? "--foreground" : "--subtle");
        pen.textAlign = c ? "right" : "left";
        pen.fillText(String(cell), c ? PADDING + step * (c + 1) : PADDING, y, step - 6);
      });
    });
  }

  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) throw new Error("The image couldn't be made.");
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `retainiq-${name}.png`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
