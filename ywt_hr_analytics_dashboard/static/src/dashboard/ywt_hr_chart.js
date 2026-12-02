/** @odoo-module **/
// Part of YoungWings Technologies. See LICENSE file for full copyright and licensing details.

import { Component, onWillStart, onWillUnmount, useEffect, useRef } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

/**
 * Thin Chart.js wrapper. ``config`` is a factory returning a fresh Chart.js
 * configuration: Chart.js mutates the object it receives, so every (re)render
 * gets its own copy. The chart is only rebuilt when the factory changes.
 */
export class YwtHrChart extends Component {
    static template = "ywt_hr_analytics_dashboard.YwtHrChart";
    static props = {
        config: Function,
        height: { type: Number, optional: true },
    };
    static defaultProps = { height: 280 };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;
        onWillStart(() => loadJS("/web/static/lib/Chart/Chart.js"));
        useEffect(
            () => this.renderChart(),
            () => [this.props.config]
        );
        onWillUnmount(() => this.destroyChart());
    }

    renderChart() {
        this.destroyChart();
        const ChartJS = window.Chart;
        if (!this.canvasRef.el || !ChartJS) {
            return;
        }
        this.chart = new ChartJS(this.canvasRef.el, this.props.config());
    }

    destroyChart() {
        if (this.chart) {
            this.chart.destroy();
            this.chart = null;
        }
    }
}
