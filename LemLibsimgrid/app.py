from flask import Flask, render_template, request, redirect, url_for, send_file, flash
import re
import csv
import math
import io
import os

app = Flask(__name__)
app.secret_key = "replace-me"

CSV_FILENAME = "data.csv"
EXPECTED_CSV_FILENAME = "expected_data.csv"

# --- helpers ---
def norm180(a):
    a = float(a)
    a = ((a + 180) % 360) - 180
    return round(a, 2)

def angle_diff(a, b):
    diff = ((a - b + 180) % 360) - 180
    return round(diff, 2)

def parse_args_from_call(s):
    m = re.search(r'\((.*)\)', s)
    if not m:
        return []
    args = m.group(1)
    parts = [p.strip() for p in args.split(',')]
    return parts

# --- parser that groups turn + move into single rows ---
def parse_lemlib_to_combined_rows(code_text):
    raw_lines = [ln.rstrip() for ln in code_text.splitlines()]
    chassis_lines = []
    for ln in raw_lines:
        if not ln:
            continue
        ln_no_comment = ln.split('//', 1)[0].strip()
        if ln_no_comment.startswith('chassis.'):
            chassis_lines.append(ln_no_comment.rstrip(';').strip())

    combined = []
    current_x = None
    current_y = None
    current_heading = None  # VEX-style

    i = 0
    while i < len(chassis_lines):
        ln = chassis_lines[i]

        if ln.startswith('chassis.setPose'):
            args = parse_args_from_call(ln)
            try:
                x = round(float(args[0]), 2)
                y = round(float(args[1]), 2)
                heading = norm180(float(args[2]))
            except Exception:
                x = round(float(args[0]) if args else 0.0, 2)
                y = round(float(args[1]) if len(args) > 1 else 0.0, 2)
                heading = norm180(float(args[2]) if len(args) > 2 else 0.0)
            current_x, current_y, current_heading = x, y, heading
            i += 1
            continue

        if ln.startswith('chassis.turnToAngle'):
            args = parse_args_from_call(ln)
            try:
                target_heading = norm180(float(args[0]))
            except Exception:
                target_heading = norm180(0.0)

            start_angle_before_turn = current_heading if current_heading is not None else target_heading
            current_heading = target_heading
            i += 1

            if i < len(chassis_lines) and chassis_lines[i].startswith('chassis.moveToPose'):
                mv = chassis_lines[i]
                mv_args = parse_args_from_call(mv)
                try:
                    end_x = round(float(mv_args[0]), 2)
                    end_y = round(float(mv_args[1]), 2)
                    end_heading = norm180(float(mv_args[2]))
                except Exception:
                    end_x = round(float(mv_args[0]) if mv_args else 0.0, 2)
                    end_y = round(float(mv_args[1]) if len(mv_args) > 1 else 0.0, 2)
                    end_heading = norm180(float(mv_args[2]) if len(mv_args) > 2 else current_heading or 0.0)

                start_x = current_x if current_x is not None else end_x
                start_y = current_y if current_y is not None else end_y

                dx = end_x - start_x
                dy = end_y - start_y
                if abs(dx) < 1e-9 and abs(dy) < 1e-9:
                    move_vector_heading = current_heading if current_heading is not None else end_heading
                else:
                    trig = math.degrees(math.atan2(dy, dx))
                    move_vector_heading = ((90 - trig + 180) % 360) - 180
                    move_vector_heading = round(move_vector_heading, 2)

                if current_heading is None:
                    forwards = True
                else:
                    delta = angle_diff(move_vector_heading, current_heading)
                    forwards = abs(delta) <= 90

                row = {
                    "start_angle": None if start_angle_before_turn is None else round(float(start_angle_before_turn), 2),
                    "end_angle": round(float(end_heading), 2),
                    "start_x": None if start_x is None else round(float(start_x), 2),
                    "end_x": round(float(end_x), 2),
                    "start_y": None if start_y is None else round(float(start_y), 2),
                    "end_y": round(float(end_y), 2),
                    "forwards": bool(forwards)
                }
                combined.append(row)

                current_x, current_y, current_heading = end_x, end_y, end_heading
                i += 1
                continue
            else:
                row = {
                    "start_angle": None if start_angle_before_turn is None else round(float(start_angle_before_turn), 2),
                    "end_angle": round(float(current_heading), 2),
                    "start_x": None if current_x is None else round(float(current_x), 2),
                    "end_x": None if current_x is None else round(float(current_x), 2),
                    "start_y": None if current_y is None else round(float(current_y), 2),
                    "end_y": None if current_y is None else round(float(current_y), 2),
                    "forwards": True
                }
                combined.append(row)
                continue

        if ln.startswith('chassis.moveToPose'):
            mv_args = parse_args_from_call(ln)
            try:
                end_x = round(float(mv_args[0]), 2)
                end_y = round(float(mv_args[1]), 2)
                end_heading = norm180(float(mv_args[2]))
            except Exception:
                end_x = round(float(mv_args[0]) if mv_args else 0.0, 2)
                end_y = round(float(mv_args[1]) if len(mv_args) > 1 else 0.0, 2)
                end_heading = norm180(float(mv_args[2]) if len(mv_args) > 2 else current_heading or 0.0)

            start_x = current_x if current_x is not None else end_x
            start_y = current_y if current_y is not None else end_y

            dx = end_x - start_x
            dy = end_y - start_y
            if abs(dx) < 1e-9 and abs(dy) < 1e-9:
                move_vector_heading = current_heading if current_heading is not None else end_heading
            else:
                trig = math.degrees(math.atan2(dy, dx))
                move_vector_heading = ((90 - trig + 180) % 360) - 180
                move_vector_heading = round(move_vector_heading, 2)

            move_heading_at_time = current_heading if current_heading is not None else end_heading
            if move_heading_at_time is None:
                forwards = True
            else:
                delta = angle_diff(move_vector_heading, move_heading_at_time)
                forwards = abs(delta) <= 90

            row = {
                "start_angle": None if current_heading is None else round(float(current_heading), 2),
                "end_angle": round(float(end_heading), 2),
                "start_x": round(float(start_x), 2),
                "end_x": round(float(end_x), 2),
                "start_y": round(float(start_y), 2),
                "end_y": round(float(end_y), 2),
                "forwards": bool(forwards)
            }
            combined.append(row)

            current_x, current_y, current_heading = end_x, end_y, end_heading
            i += 1
            continue

        i += 1

    return combined

def combined_rows_to_csv_bytes(rows):
    out = io.StringIO()
    writer = csv.writer(out)
    header = ["start_angle", "end_angle", "start_x", "end_x", "start_y", "end_y", "forwards"]
    writer.writerow(header)
    for r in rows:
        writer.writerow([
            "" if r["start_angle"] is None else f"{r['start_angle']:.2f}",
            "" if r["end_angle"] is None else f"{r['end_angle']:.2f}",
            "" if r["start_x"] is None else f"{r['start_x']:.2f}",
            "" if r["end_x"] is None else f"{r['end_x']:.2f}",
            "" if r["start_y"] is None else f"{r['start_y']:.2f}",
            "" if r["end_y"] is None else f"{r['end_y']:.2f}",
            "True" if r["forwards"] else "False"
        ])
    data = out.getvalue().encode("utf-8")
    out.close()
    return data

# --- Flask routes ---
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/convert", methods=["GET"])
def convert():
    return render_template("convert.html",
                           csv_exists=os.path.exists(CSV_FILENAME),
                           expected_csv_exists=os.path.exists(EXPECTED_CSV_FILENAME))

@app.route("/save_actions", methods=["POST"])
def save_actions():
    # Determine which action (button) was pressed.
    action_type = request.form.get("action_type", "save")

    if action_type == "save_expected":
        code = request.form.get("expected_code", "")
        target_file = EXPECTED_CSV_FILENAME
    else:
        code = request.form.get("lemlib_code", "")
        target_file = CSV_FILENAME

    if not code.strip():
        flash("No LemLib code provided for that field", "error")
        return redirect(url_for("convert"))

    rows = parse_lemlib_to_combined_rows(code)
    csv_bytes = combined_rows_to_csv_bytes(rows)

    with open(target_file, "wb") as f:
        f.write(csv_bytes)

    flash(f"Saved {len(rows)} rows to {target_file}", "success")
    return redirect(url_for("convert"))

@app.route("/download_csv/<which>")
def download_csv(which):
    if which == "expected":
        fn = EXPECTED_CSV_FILENAME
    else:
        fn = CSV_FILENAME

    if not os.path.exists(fn):
        flash("CSV file not found. Generate it first.", "error")
        return redirect(url_for("convert"))
    return send_file(fn, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True,port=5000)
