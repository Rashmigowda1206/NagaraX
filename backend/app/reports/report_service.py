from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    AccidentHotspot,
    ModelMetric,
    ModelRegistry,
    Road,
    TrafficObservation,
    TrafficViolation,
)

settings = get_settings()

REPORT_TYPES = [
    {"id": "daily_traffic", "name": "Daily Bengaluru Traffic Report", "source": "Kaggle: Banglore_traffic_Dataset"},
    {"id": "weekly_congestion", "name": "Weekly Congestion Report", "source": "Kaggle: Banglore_traffic_Dataset"},
    {"id": "monthly_traffic", "name": "Monthly Traffic Report", "source": "Kaggle: Banglore_traffic_Dataset"},
    {"id": "accident_hotspots", "name": "Accident Hotspot Report", "source": "Bengaluru Hotspots / OpenCity & Kaggle"},
    {"id": "traffic_violations", "name": "Traffic Violation Report", "source": "Bengaluru Traffic Police / OpenCity"},
    {"id": "peak_hour_analysis", "name": "Peak-Hour & Temporal Analysis Report", "source": "Kaggle Historical Timestamps"},
    {"id": "road_network", "name": "Road Network Intelligence Report", "source": "OpenStreetMap + NetworkX"},
    {"id": "ml_predictions", "name": "ML Prediction & Model Evaluation Report", "source": "TrafficIQ ML Registry"},
]


def _collect_report_data(
    db: Session,
    report_type: str,
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    meta = next((r for r in REPORT_TYPES if r["id"] == report_type), REPORT_TYPES[0])
    area_label = area or "All Bengaluru Monitored Areas"

    if report_type in ("daily_traffic", "weekly_congestion", "monthly_traffic", "peak_hour_analysis"):
        q = db.query(TrafficObservation).filter(TrafficObservation.data_mode == "HISTORICAL")
        if area:
            q = q.filter(TrafficObservation.area_name.ilike(f"%{area}%"))
        if date_from:
            q = q.filter(TrafficObservation.observed_date >= date_from)
        if date_to:
            q = q.filter(TrafficObservation.observed_date <= date_to)
        rows = q.order_by(TrafficObservation.observed_date.desc()).limit(5000).all()
        df = pd.DataFrame(
            [
                {
                    "Date": str(r.observed_date),
                    "Area": r.area_name,
                    "Road": r.road_name,
                    "Volume": r.traffic_volume,
                    "Avg Speed (km/h)": round(r.average_speed, 2),
                    "Congestion (%)": round(r.congestion_level, 2),
                    "TTI": round(r.travel_time_index, 3),
                    "Category": r.congestion_category,
                    "Weather": r.weather_conditions,
                }
                for r in rows
            ]
        )
        if not df.empty:
            summary_df = (
                df.groupby(["Area", "Road"], as_index=False)
                .agg(
                    Observations=("Volume", "count"),
                    Avg_Volume=("Volume", "mean"),
                    Avg_Speed_KPH=("Avg Speed (km/h)", "mean"),
                    Avg_Congestion_Pct=("Congestion (%)", "mean"),
                    Avg_TTI=("TTI", "mean"),
                )
                .round(2)
                .sort_values("Avg_Congestion_Pct", ascending=False)
            )
            period = f"{df['Date'].min()} to {df['Date'].max()}"
            obs = [
                f"Analyzed {len(df):,} verified historical observations across {df['Road'].nunique()} Bengaluru roads.",
                f"Highest congestion corridor: {summary_df.iloc[0]['Road']} ({summary_df.iloc[0]['Area']}) at {summary_df.iloc[0]['Avg_Congestion_Pct']}%.",
                f"Overall average speed: {df['Avg Speed (km/h)'].mean():.1f} km/h; average volume: {df['Volume'].mean():,.0f} vehicles.",
            ]
        else:
            summary_df = pd.DataFrame(columns=["Notice"])
            period = "No matching records"
            obs = ["No records matched the selected filter criteria."]
        return {
            "title": meta["name"],
            "source": meta["source"],
            "area": area_label,
            "date_range": period,
            "table": summary_df,
            "raw_table": df,
            "observations": obs,
            "chart_col": ("Road", "Avg_Congestion_Pct") if not summary_df.empty else None,
        }

    if report_type == "accident_hotspots":
        hs = db.query(AccidentHotspot).order_by(AccidentHotspot.record_count.desc()).all()
        df = pd.DataFrame(
            [
                {
                    "Code": h.hotspot_code,
                    "Area": h.area_name,
                    "Location": h.location_label,
                    "Label": h.classification_label,
                    "Historical Count": h.record_count,
                    "Exposure Risk": h.exposure_adjusted_risk,
                    "Period": h.data_period,
                    "Source": h.source,
                }
                for h in hs
            ]
        )
        obs = [
            f"Identified {len(df)} historical concentration zones in Bengaluru.",
            "Hotspots reflect historical concentration and exposure-normalized ratios; they are not real-time crash predictions.",
        ]
        return {
            "title": meta["name"],
            "source": meta["source"],
            "area": area_label,
            "date_range": hs[0].data_period if hs else "N/A",
            "table": df,
            "raw_table": df,
            "observations": obs,
            "chart_col": ("Location", "Historical Count") if not df.empty else None,
        }

    if report_type == "traffic_violations":
        vs = db.query(TrafficViolation).all()
        df = pd.DataFrame(
            [
                {
                    "Area": v.area_name,
                    "Category": v.violation_category,
                    "Count": v.violation_count,
                    "Fine (INR)": v.fine_amount_inr or 0,
                    "Date": str(v.recorded_date or v.month_label or "N/A"),
                    "Precision": v.geographic_precision,
                    "Source": v.source,
                }
                for v in vs
            ]
        )
        obs = (
            [f"Total violation records loaded: {len(df)}."]
            if not df.empty
            else ["No OpenCity violation dataset imported yet (OpenCity automated fetch is blocked by Cloudflare; upload CSV via Dataset Management)."]
        )
        return {
            "title": meta["name"],
            "source": meta["source"],
            "area": area_label,
            "date_range": "Imported Records" if not df.empty else "Awaiting Upload",
            "table": df,
            "raw_table": df,
            "observations": obs,
            "chart_col": ("Category", "Count") if not df.empty else None,
        }

    if report_type == "road_network":
        roads = db.query(Road).order_by(Road.betweenness_centrality.desc()).limit(50).all()
        df = pd.DataFrame(
            [
                {
                    "Road Name": r.name,
                    "Class": r.highway_class,
                    "Length (km)": round(r.length_km, 3),
                    "Lanes": r.lanes or "N/A",
                    "Degree Centrality": r.degree_centrality,
                    "Betweenness": r.betweenness_centrality,
                    "Source": r.source,
                }
                for r in roads
            ]
        )
        obs = [
            f"Top {len(df)} Bengaluru OSM road links ranked by structural betweenness centrality.",
            "Note: Graph centrality measures network connectivity, not live traffic congestion.",
        ]
        return {
            "title": meta["name"],
            "source": meta["source"],
            "area": "Bengaluru Metropolitan Network",
            "date_range": "OpenStreetMap Snapshot",
            "table": df,
            "raw_table": df,
            "observations": obs,
            "chart_col": ("Road Name", "Betweenness") if not df.empty else None,
        }

    # ml_predictions
    models = db.query(ModelRegistry).order_by(ModelRegistry.trained_at.desc()).all()
    rows = []
    for m in models:
        metrics = db.query(ModelMetric).filter(ModelMetric.model_id == m.id).all()
        m_str = ", ".join(f"{x.metric_name}={x.metric_value}" for x in metrics)
        rows.append(
            {
                "Task": m.task_name,
                "Algorithm": m.algorithm,
                "Version": m.version,
                "Active": "YES" if m.is_active else "NO",
                "Train Rows": m.train_rows,
                "Test Rows": m.test_rows,
                "Metrics": m_str,
            }
        )
    df = pd.DataFrame(rows)
    return {
        "title": meta["name"],
        "source": meta["source"],
        "area": "Bengaluru All Corridors",
        "date_range": "Latest Trained Registry",
        "table": df,
        "raw_table": df,
        "observations": [f"Registered {len(df)} model runs with chronological evaluation metrics."],
        "chart_col": None,
    }


def generate_report_bytes(
    db: Session,
    report_type: str,
    fmt: str,
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> tuple[bytes, str, str]:
    data = _collect_report_data(db, report_type, area, date_from, date_to)
    fmt = fmt.lower()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    df: pd.DataFrame = data["table"]

    if fmt == "csv":
        out_df = data["raw_table"] if not data["raw_table"].empty else df
        return out_df.to_csv(index=False).encode("utf-8"), "text/csv", f"trafficiq_{report_type}_{ts}.csv"

    if fmt in ("xlsx", "excel"):
        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["TRAFFICIQ – BENGALURU SMART CITY COMMAND CENTRE"])
        ws["A1"].font = Font(bold=True, size=14, color="080D1C")
        ws.append(["Report", data["title"]])
        ws.append(["Geographic Scope", f"Bengaluru, Karnataka, India ({data['area']})"])
        ws.append(["Date Range", data["date_range"]])
        ws.append(["Data Source", data["source"]])
        ws.append([])
        for obs in data["observations"]:
            ws.append(["Insight", obs])
        ws.append([])
        if not df.empty:
            ws.append(list(df.columns))
            hdr_row = ws.max_row
            for col_idx in range(1, len(df.columns) + 1):
                c = ws.cell(row=hdr_row, column=col_idx)
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill(start_color="17244A", end_color="17244A", fill_type="solid")
            for row in df.head(500).itertuples(index=False):
                ws.append(list(row))
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"trafficiq_{report_type}_{ts}.xlsx",
        )

    if fmt == "pdf":
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=32, rightMargin=32, topMargin=32, bottomMargin=32)
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"<b>TRAFFICIQ – {data['title']}</b>", styles["Title"]),
            Paragraph(f"<b>City:</b> Bengaluru, Karnataka, India | <b>Scope:</b> {data['area']}", styles["Normal"]),
            Paragraph(f"<b>Date Range:</b> {data['date_range']} | <b>Source:</b> {data['source']}", styles["Normal"]),
            Spacer(1, 10),
        ]
        for obs in data["observations"]:
            story.append(Paragraph(f"• {obs}", styles["Normal"]))
        story.append(Spacer(1, 12))

        if data.get("chart_col") and not df.empty:
            x_col, y_col = data["chart_col"]
            top_df = df.head(10)
            fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=130)
            fig.patch.set_facecolor("#080D1C")
            ax.set_facecolor("#111A35")
            ax.barh(top_df[x_col].astype(str)[::-1], pd.to_numeric(top_df[y_col], errors="coerce").fillna(0)[::-1], color="#38D8F2")
            ax.tick_params(colors="#F4F7FF", labelsize=8)
            ax.set_title(f"{y_col} by {x_col}", color="#F4F7FF", fontsize=10)
            plt.tight_layout()
            img_buf = io.BytesIO()
            fig.savefig(img_buf, format="png")
            plt.close(fig)
            img_buf.seek(0)
            story.append(Image(img_buf, width=480, height=200))
            story.append(Spacer(1, 10))

        if not df.empty:
            tbl_data = [list(df.columns)] + [[str(x)[:28] for x in row] for row in df.head(25).itertuples(index=False)]
            t = Table(tbl_data, repeatRows=1)
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17244A")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#347FFF")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F4F7FF"), colors.white]),
                    ]
                )
            )
            story.append(t)

        doc.build(story)
        return buf.getvalue(), "application/pdf", f"trafficiq_{report_type}_{ts}.pdf"

    raise ValueError(f"Unsupported report format '{fmt}'. Choose pdf, xlsx, or csv.")
