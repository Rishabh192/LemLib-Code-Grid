import csv
import re

def parse_lemlib_code(code: str, csv_filename="data.csv"):
    """
    Parse LemLib chassis code into movements and turns,
    round all numeric values to 2 decimal places,
    and save results in a CSV.
    """

    lines = code.splitlines()
    data = []

    # Regex patterns
    pose_pattern = re.compile(r"chassis\.setPose\(([^)]+)\);")
    move_pattern = re.compile(r"chassis\.moveToPose\(([^)]+)\);")
    turn_pattern = re.compile(r"chassis\.turnToAngle\(([^)]+)\);")

    for line in lines:
        line = line.strip()
        if not line.startswith("chassis."):
            continue  # skip comments or unrelated code

        # setPose
        if pose_pattern.match(line):
            args = [round(float(x), 2) for x in pose_pattern.match(line).group(1).split(",")]
            data.append({
                "type": "setPose",
                "x": args[0],
                "y": args[1],
                "angle": args[2]
            })

        # moveToPose
        elif move_pattern.match(line):
            args = move_pattern.match(line).group(1).split(",")
            x, y, angle = [round(float(a), 2) for a in args[:3]]
            data.append({
                "type": "move",
                "x": x,
                "y": y,
                "angle": angle
            })

        # turnToAngle
        elif turn_pattern.match(line):
            angle = round(float(turn_pattern.match(line).group(1)), 2)
            data.append({
                "type": "turn",
                "x": "",
                "y": "",
                "angle": angle
            })

    # Save to CSV
    with open(csv_filename, "w", newline="") as csvfile:
        fieldnames = ["type", "x", "y", "angle"]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)

    return csv_filename
