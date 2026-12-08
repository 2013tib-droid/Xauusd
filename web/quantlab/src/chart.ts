import type { Candle } from './api.js';

export class CandleChart {
  private candles: Candle[] = [];
  private timezone = 'UTC';
  private index = -1;
  private widthForPlot = 1;

  constructor(private canvas: HTMLCanvasElement, private inspect: (index: number) => void) {
    new ResizeObserver(() => this.draw()).observe(this.canvas);
    this.canvas.addEventListener('pointermove', event => {
      if (event.pointerType === 'mouse') this.point(event);
    });
    this.canvas.addEventListener('pointerdown', event => this.point(event));
    this.canvas.addEventListener('pointerleave', () => this.draw());
  }

  private point(event: PointerEvent) {
    if (!this.candles.length || event.offsetX > this.widthForPlot) return;
    this.index = Math.max(0, Math.min(this.candles.length - 1,
      Math.floor((event.offsetX - 13) / (this.widthForPlot - 13) * this.candles.length)));
    this.inspect(this.index);
    this.draw(this.index);
  }

  set(candles: Candle[], timezone: string) {
    this.candles = candles;
    this.timezone = timezone;
    this.index = candles.length - 1;
    this.draw();
  }

  draw(highlight = -1) {
    const ctx = this.canvas.getContext('2d');
    const { width, height } = this.canvas.getBoundingClientRect();
    if (!ctx || width < 80 || height < 80 || !this.candles.length) return;
    const dpr = Math.min(devicePixelRatio, 3);
    this.canvas.width = Math.round(width * dpr);
    this.canvas.height = Math.round(height * dpr);
    ctx.scale(dpr, dpr);

    const left = 13;
    const right = width - 71;
    const top = 16;
    const bottom = height - 29;
    this.widthForPlot = right;
    const high = Math.max(...this.candles.map(c => c.bid.high));
    const low = Math.min(...this.candles.map(c => c.bid.low));
    const spread = Math.max(high - low, .05);
    const pad = spread * .08;
    const max = high + pad;
    const delta = max - (low - pad);
    const y = (price: number) => top + (max - price) / delta * (bottom - top);
    const step = (right - left) / this.candles.length;
    const x = (i: number) => left + step * (i + .5);
    const priceFormat = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const tickTime = new Intl.DateTimeFormat('en-GB', { timeZone: this.timezone, hour: '2-digit', minute: '2-digit' });
    const timeTicks = width < 450 ? 3 : 6;
    ctx.font = '12px ui-monospace, monospace';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#a9adb8';
    ctx.strokeStyle = '#2a2e36';
    for (let i = 0; i <= 5; i++) {
      const price = max - i * delta / 5;
      const yy = Math.round(y(price)) + .5;
      ctx.beginPath();
      ctx.moveTo(left, yy);
      ctx.lineTo(right, yy);
      ctx.stroke();
      ctx.fillText(priceFormat.format(price), right + 7, yy);
    }
    const ticks = new Set<number>();
    for (let i = 0; i < timeTicks; i++) ticks.add(Math.floor(i * this.candles.length / timeTicks));
    for (const i of ticks) {
      const xx = Math.max(left + 17, Math.min(x(i), right - 17));
      ctx.beginPath();
      ctx.moveTo(xx, top);
      ctx.lineTo(xx, bottom);
      ctx.stroke();
      ctx.textAlign = 'center';
      ctx.fillText(tickTime.format(new Date(this.candles[i]!.opens_at)), xx, bottom + 15);
    }
    const body = Math.max(1, Math.min(step * .64, 12));
    this.candles.forEach(({ bid }, i) => {
      const xx = x(i);
      const up = bid.close >= bid.open;
      ctx.strokeStyle = ctx.fillStyle = up ? '#69d9b0' : '#f28d91';
      ctx.beginPath();
      ctx.moveTo(xx, y(bid.high));
      ctx.lineTo(xx, y(bid.low));
      ctx.stroke();
      ctx.fillRect(xx - body / 2, Math.min(y(bid.open), y(bid.close)), body, Math.max(1, Math.abs(y(bid.open) - y(bid.close))));
    });
    const last = this.candles.at(-1)!;
    const yy = y(last.bid.close);
    ctx.setLineDash([3, 5]);
    ctx.strokeStyle = '#c5a069';
    ctx.beginPath();
    ctx.moveTo(left, yy);
    ctx.lineTo(right, yy);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#302618';
    ctx.fillRect(right + 2, yy - 10, width - right - 5, 20);
    ctx.fillStyle = '#f0c075';
    ctx.textAlign = 'left';
    ctx.fillText(priceFormat.format(last.bid.close), right + 6, yy);
    if (highlight < 0) return;
    const { bid, opens_at } = this.candles[highlight]!;
    const xx = x(highlight);
    ctx.strokeStyle = '#a9adb8';
    ctx.beginPath();
    ctx.moveTo(xx, top);
    ctx.lineTo(xx, bottom);
    ctx.stroke();
    const info = tickTime.format(new Date(opens_at)) + '   C ' + priceFormat.format(bid.close);
    ctx.fillStyle = '#272d37';
    ctx.fillRect(left, 2, ctx.measureText(info).width + 14, 22);
    ctx.fillStyle = '#f0f0ed';
    ctx.fillText(info, left + 7, 13);
  }
}
