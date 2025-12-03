#!/usr/bin/env python3
"""Lightweight smoke ASCII art with fortune and embedded text"""
import random
import math
import subprocess
import shutil
import platform
import os
from datetime import datetime

# Smoke characters and colors
DENSITY_CHARS = " .·:░▒▓█"
SMOKE_GRADIENT = [
    "\033[38;5;236m",
    "\033[38;5;238m",
    "\033[38;5;240m",
    "\033[38;5;242m",
    "\033[38;5;244m",
    "\033[38;5;246m",
    "\033[38;5;248m",
    "\033[38;5;250m",
]
# Text colors: white foreground on black background
WHITE_ON_BLACK = "\033[97m\033[40m"
BLACK_BG = "\033[40m"
YELLOW = "\033[93m"
RESET = "\033[0m"

FORTUNES = [
    "The best time to plant a tree was 20 years ago. The second best time is now.",
    "Code is like humor. When you have to explain it, it's bad.",
    "First, solve the problem. Then, write the code.",
    "Simplicity is the soul of efficiency.",
    "Make it work, make it right, make it fast.",
    "The only way to go fast, is to go well.",
    "Clean code always looks like it was written by someone who cares.",
    "Any fool can write code that a computer can understand. Good programmers write code that humans can understand.",
    "Programs must be written for people to read, and only incidentally for machines to execute.",
    "The art of programming is the art of organizing complexity.",
]

class PerlinNoise:
    """Simplified Perlin noise generator"""
    def __init__(self, seed=None):
        if seed:
            random.seed(seed)
        self.permutation = list(range(256))
        random.shuffle(self.permutation)
        self.permutation *= 2

    def fade(self, t):
        return t * t * t * (t * (t * 6 - 15) + 10)

    def lerp(self, t, a, b):
        return a + t * (b - a)

    def grad(self, hash_val, x, y):
        h = hash_val & 3
        u = x if h < 2 else y
        v = y if h < 2 else x
        return (u if (h & 1) == 0 else -u) + (v if (h & 2) == 0 else -v)

    def noise(self, x, y):
        X = int(x) & 255
        Y = int(y) & 255
        x -= int(x)
        y -= int(y)
        u = self.fade(x)
        v = self.fade(y)
        a = self.permutation[X] + Y
        b = self.permutation[X + 1] + Y
        return self.lerp(v,
            self.lerp(u, self.grad(self.permutation[a], x, y),
                         self.grad(self.permutation[b], x - 1, y)),
            self.lerp(u, self.grad(self.permutation[a + 1], x, y - 1),
                         self.grad(self.permutation[b + 1], x - 1, y - 1)))

def create_text_mask(text, width, height, text_height=3, y_offset=0, x_offset=0):
    """Create a boolean mask and character map for where text should appear (using regular UTF-8 text)"""
    text_width = len(text)

    # Center the text
    start_y = max(0, min(height - text_height, (height - text_height) // 2 + y_offset))
    start_x = max(0, min(width - text_width, (width - text_width) // 2 + x_offset))

    mask = [[False for _ in range(width)] for _ in range(height)]
    chars = [[' ' for _ in range(width)] for _ in range(height)]

    # Create a box cutout for the entire text area
    end_y = min(height, start_y + text_height)
    end_x = min(width, start_x + text_width)

    for y in range(start_y, end_y):
        for x in range(start_x, end_x):
            mask[y][x] = True

    # Place text characters in the middle row
    middle_row = start_y + text_height // 2
    if 0 <= middle_row < height:
        for col_idx, char in enumerate(text):
            x = start_x + col_idx
            if 0 <= x < width:
                chars[middle_row][x] = char

    return mask, chars

def generate_smoke(width=80, height=20, seed=None, text=None, text_height=3, y_offset=0, x_offset=0):
    """Generate smoke field with optional embedded text"""
    noise = PerlinNoise(seed)

    def turbulence(x, y):
        value = 0
        scale = 0.02
        amplitude = 1.0
        for _ in range(3):
            value += amplitude * noise.noise(x * scale, y * scale)
            scale *= 2
            amplitude *= 0.5
        return value

    # Create text mask and chars if text is provided
    text_mask = None
    text_chars = None
    if text:
        text_mask, text_chars = create_text_mask(text, width, height, text_height, y_offset, x_offset)

    field = []
    for y in range(height):
        row = []
        for x in range(width):
            # Check if this position should show text
            if text_mask and text_mask[y][x]:
                # Black out text areas
                density = -1.0
            else:
                # Generate smoke
                flow_y = y + turbulence(x * 0.5, y * 0.3) * 10
                flow_x = x + turbulence(x * 0.3, y * 0.5) * 15
                angle = turbulence(x * 0.1, y * 0.1) * math.pi * 2
                swirl_x = flow_x + math.cos(angle) * 5
                swirl_y = flow_y + math.sin(angle) * 5
                density = turbulence(swirl_x, swirl_y)
                density *= (1.0 - (y / height) * 0.7)
            row.append(density)
        field.append(row)

    # Return field and text data for rendering
    text_data = None
    if text:
        text_data = {'mask': text_mask, 'chars': text_chars}
    return field, text_data

def render_smoke(field, text_data=None):
    """Render smoke field with colors and optional text overlay"""
    output = []
    for y, row in enumerate(field):
        line = ""
        for x, value in enumerate(row):
            normalized = max(0, min(1, (value + 1) / 2))
            color_idx = int(normalized * (len(SMOKE_GRADIENT) - 1))
            char_idx = int(normalized * (len(DENSITY_CHARS) - 1))

            # Check if we should render text at this position
            if text_data and text_data['mask'][y][x]:
                # Render the actual text character in white on black background
                char = text_data['chars'][y][x]
                line += f"{WHITE_ON_BLACK}{char}"
            else:
                line += f"{BLACK_BG}{SMOKE_GRADIENT[color_idx]}{DENSITY_CHARS[char_idx]}"
        line += RESET
        output.append(line)
    return output

def add_system_stats_sidebar(smoke_lines, stats):
    """Add system stats to the right side of smoke output"""
    if not stats:
        return "\n".join(smoke_lines)

    term_width = get_terminal_width()

    # Calculate stats panel width (label + bar + percentage)
    stats_width = 40  # Adjust based on content
    smoke_width = len(smoke_lines[0]) if smoke_lines else 0

    # Use ANSI escape codes to strip colors when measuring
    import re
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    smoke_width_visible = len(ansi_escape.sub('', smoke_lines[0])) if smoke_lines else 0

    # Check if we have room for stats
    if term_width < smoke_width_visible + stats_width + 5:
        # Not enough room, put stats below
        result = smoke_lines + [''] + [f"  {label:12s} {value}" for label, value in stats]
        return "\n".join(result)

    # Add padding and stats on the right
    result = []
    padding = 3

    for i, line in enumerate(smoke_lines):
        # Calculate visible width (without ANSI codes)
        visible_width = len(ansi_escape.sub('', line))
        spaces_needed = smoke_width_visible - visible_width + padding

        if i < len(stats):
            label, value = stats[i]
            stat_line = f"{label:12s} {value}"
            result.append(f"{line}{' ' * spaces_needed}{stat_line}")
        else:
            result.append(line)

    return "\n".join(result)

def get_terminal_width():
    """Get terminal width, default to 80 if unable to detect"""
    try:
        return shutil.get_terminal_size().columns
    except:
        return 80

def get_system_info():
    """Get system information including packages needing updates"""
    info = []

    # Get OS version
    try:
        with open('/etc/os-release', 'r') as f:
            os_data = {}
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    os_data[key] = value.strip('"')

            if 'PRETTY_NAME' in os_data:
                info.append(f"OS: {os_data['PRETTY_NAME']}")
            elif 'NAME' in os_data and 'VERSION' in os_data:
                info.append(f"OS: {os_data['NAME']} {os_data['VERSION']}")
    except:
        # Fallback to platform module
        info.append(f"OS: {platform.system()} {platform.release()}")

    # Get kernel version
    try:
        info.append(f"Kernel: {platform.release()}")
    except:
        pass

    # Get packages needing updates (apt-based systems)
    try:
        # Check if apt is available
        if shutil.which('apt'):
            result = subprocess.run(
                ['apt', 'list', '--upgradable'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                # Count lines minus the header
                lines = result.stdout.strip().split('\n')
                upgradable = len([l for l in lines if l and not l.startswith('Listing')])
                if upgradable > 0:
                    info.append(f"{WHITE_ON_BLACK}Packages needing updates: {upgradable}{RESET}")
                else:
                    info.append("Packages: All up to date")
    except:
        pass

    # Check for security updates (Ubuntu/Debian)
    try:
        if shutil.which('apt'):
            result = subprocess.run(
                ['apt', 'list', '--upgradable'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                security_updates = len([l for l in result.stdout.split('\n') if 'security' in l.lower()])
                if security_updates > 0:
                    info.append(f"{WHITE_ON_BLACK}Security updates available: {security_updates}{RESET}")
    except:
        pass

    return info

def create_bar_graph(percentage, width=20):
    """Create a simple bar graph from percentage (0-100)"""
    filled = int((percentage / 100) * width)
    empty = width - filled
    bar = "█" * filled + "░" * empty
    return f"{bar} {percentage:5.1f}%"

def get_system_stats():
    """Get system statistics for display"""
    stats = []

    # CPU Load
    try:
        load1, load5, load15 = os.getloadavg()
        cpu_count = os.cpu_count() or 1
        load_percent = (load1 / cpu_count) * 100
        stats.append(("CPU Load", create_bar_graph(min(load_percent, 100), 15)))
    except:
        pass

    # Memory usage
    try:
        with open('/proc/meminfo', 'r') as f:
            meminfo = {}
            for line in f:
                parts = line.split(':')
                if len(parts) == 2:
                    key = parts[0].strip()
                    value = int(parts[1].strip().split()[0])
                    meminfo[key] = value

        total = meminfo.get('MemTotal', 0)
        available = meminfo.get('MemAvailable', 0)
        used = total - available
        mem_percent = (used / total * 100) if total > 0 else 0
        stats.append(("Memory", create_bar_graph(mem_percent, 15)))
    except:
        pass

    # Disk usage
    try:
        result = subprocess.run(['df', '-h', '/'], capture_output=True, text=True, timeout=2)
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            if len(lines) >= 2:
                parts = lines[1].split()
                if len(parts) >= 5:
                    disk_percent = float(parts[4].rstrip('%'))
                    stats.append(("Disk /", create_bar_graph(disk_percent, 15)))
    except:
        pass

    # Temperature
    try:
        temp_files = [
            '/sys/class/thermal/thermal_zone0/temp',
            '/sys/class/hwmon/hwmon0/temp1_input',
            '/sys/class/hwmon/hwmon1/temp1_input',
        ]

        for temp_file in temp_files:
            try:
                with open(temp_file, 'r') as f:
                    temp = int(f.read().strip()) / 1000
                    temp_percent = min((temp / 100) * 100, 100)
                    stats.append(("Temp", f"{temp:5.1f}°C"))
                    break
            except:
                continue
    except:
        pass

    return stats

def check_reboot_required():
    """Check if system reboot is required"""
    return os.path.exists('/var/run/reboot-required')

def generate_ascii_art(text, font=None):
    """Generate ASCII art using figlet or toilet"""
    # Try figlet first
    figlet_cmd = shutil.which('figlet')
    if figlet_cmd:
        try:
            cmd = [figlet_cmd]
            if font:
                cmd.extend(['-f', font])
            cmd.append(text)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                return result.stdout.rstrip('\n').split('\n')
        except (subprocess.TimeoutExpired, subprocess.SubprocessError):
            pass

    # Try toilet as fallback
    toilet_cmd = shutil.which('toilet')
    if toilet_cmd:
        try:
            cmd = [toilet_cmd]
            if font:
                cmd.extend(['-f', font])
            cmd.append(text)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                return result.stdout.rstrip('\n').split('\n')
        except (subprocess.TimeoutExpired, subprocess.SubprocessError):
            pass

    # Fallback to regular text
    return [text]

def create_multiline_text_mask(text_lines, width, height, y_offset=0, x_offset=0):
    """Create a boolean mask and character map for multi-line text (like ASCII art)"""
    if not text_lines:
        text_lines = ['']

    text_height = len(text_lines)
    text_width = max(len(line) for line in text_lines) if text_lines else 0

    # Center the text
    start_y = max(0, min(height - text_height, (height - text_height) // 2 + y_offset))
    start_x = max(0, min(width - text_width, (width - text_width) // 2 + x_offset))

    mask = [[False for _ in range(width)] for _ in range(height)]
    chars = [[' ' for _ in range(width)] for _ in range(height)]

    # Create a box cutout for the entire text area
    end_y = min(height, start_y + text_height)
    end_x = min(width, start_x + text_width)

    for y in range(start_y, end_y):
        for x in range(start_x, end_x):
            mask[y][x] = True

    # Place each line of the ASCII art
    for row_idx, line in enumerate(text_lines):
        y = start_y + row_idx
        if 0 <= y < height:
            for col_idx, char in enumerate(line):
                x = start_x + col_idx
                if 0 <= x < width:
                    chars[y][x] = char

    return mask, chars

def main():
    import argparse
    import textwrap

    parser = argparse.ArgumentParser(description='Generate smoke ASCII art with embedded text')
    parser.add_argument('text', nargs='?', help='Custom text to display')
    parser.add_argument('--text-height', type=int, default=3, help='Height in rows for regular text (default: 3)')
    parser.add_argument('--block-time', nargs='?', const='standard', metavar='FONT',
                        help='Use block letters for time with optional font (e.g., small, banner, slant). Default: standard')
    parser.add_argument('--block-fortune', nargs='?', const='standard', metavar='FONT',
                        help='Use block letters for fortune with optional font (e.g., small, banner, slant). Default: standard')
    parser.add_argument('--smoke-above', type=int, default=2, help='Lines of smoke above text (default: 2)')
    parser.add_argument('--smoke-below', type=int, default=2, help='Lines of smoke below text (default: 2)')
    parser.add_argument('--smoke-between', type=int, default=2, help='Lines of smoke between time and fortune (default: 2)')

    args = parser.parse_args()

    # Get terminal width
    term_width = get_terminal_width()

    # Custom text mode
    if args.text:
        height = 20

        # Generate ASCII art if requested (for custom text, always use block if specified)
        if args.block_time or args.block_fortune:  # Use block for custom text if either flag is set
            # Use whichever block font was specified
            font = args.block_time if args.block_time else args.block_fortune
            text_lines = generate_ascii_art(args.text, font)
            # Generate smoke with multi-line text
            seed = random.randint(0, 1000000)

            # Calculate height needed
            text_height = len(text_lines)
            height = max(height, text_height + 4)

            # Create mask for ASCII art
            noise = PerlinNoise(seed)
            def turbulence(x, y):
                value = 0
                scale = 0.02
                amplitude = 1.0
                for _ in range(3):
                    value += amplitude * noise.noise(x * scale, y * scale)
                    scale *= 2
                    amplitude *= 0.5
                return value

            text_mask, text_chars = create_multiline_text_mask(text_lines, term_width, height, y_offset=0, x_offset=0)

            # Generate smoke field
            field = []
            for y in range(height):
                row = []
                for x in range(term_width):
                    if text_mask[y][x]:
                        density = -1.0  # Black out text areas
                    else:
                        flow_y = y + turbulence(x * 0.5, y * 0.3) * 10
                        flow_x = x + turbulence(x * 0.3, y * 0.5) * 15
                        angle = turbulence(x * 0.1, y * 0.1) * math.pi * 2
                        swirl_x = flow_x + math.cos(angle) * 5
                        swirl_y = flow_y + math.sin(angle) * 5
                        density = turbulence(swirl_x, swirl_y)
                        density *= (1.0 - (y / height) * 0.7)
                    row.append(density)
                field.append(row)

            text_data = {'mask': text_mask, 'chars': text_chars}
            smoke_lines = render_smoke(field, text_data)
            sys_stats = get_system_stats()
            print(add_system_stats_sidebar(smoke_lines, sys_stats))
        else:
            # Use regular text
            seed = random.randint(0, 1000000)
            field, text_data = generate_smoke(width=term_width, height=height, seed=seed,
                                             text=args.text, text_height=args.text_height)
            smoke_lines = render_smoke(field, text_data)
            sys_stats = get_system_stats()
            print(add_system_stats_sidebar(smoke_lines, sys_stats))
        print()

        # Display system information
        sys_info = get_system_info()
        if sys_info:
            for line in sys_info:
                print(line)

        # Check for reboot required
        if check_reboot_required():
            print()
            print(f"{YELLOW}⚠️  SYSTEM REBOOT REQUIRED  ⚠️{RESET}")
    else:
        # Default MOTD mode: show time with fortune below
        now = datetime.now().strftime("%H:%M:%S")
        fortune = random.choice(FORTUNES)

        # Generate time text (block or regular)
        if args.block_time:
            time_lines = generate_ascii_art(now, args.block_time)
        else:
            time_lines = [now]  # Single line

        # Generate fortune text (block or regular)
        if args.block_fortune:
            # For block fortune, don't wrap - let figlet handle it
            fortune_lines = generate_ascii_art(fortune, args.block_fortune)
        else:
            # For regular fortune, wrap to fit
            max_fortune_width = min(60, term_width - 10)
            if len(fortune) > max_fortune_width:
                fortune_lines = textwrap.wrap(fortune, width=max_fortune_width)
            else:
                fortune_lines = [fortune]

        # Calculate dimensions with user-specified spacing
        time_height = len(time_lines)
        fortune_height = len(fortune_lines)
        spacing = args.smoke_between
        smoke_height = args.smoke_above + time_height + spacing + fortune_height + args.smoke_below

        # Generate smoke
        seed = random.randint(0, 1000000)
        noise = PerlinNoise(seed)

        def turbulence(x, y):
            value = 0
            scale = 0.02
            amplitude = 1.0
            for _ in range(3):
                value += amplitude * noise.noise(x * scale, y * scale)
                scale *= 2
                amplitude *= 0.5
            return value

        # Create combined mask and chars for time and fortune
        combined_mask = [[False for _ in range(term_width)] for _ in range(smoke_height)]
        combined_chars = [[' ' for _ in range(term_width)] for _ in range(smoke_height)]

        # Add time mask - position at smoke_above
        # Offset calculation: we want start_y = args.smoke_above
        # create_multiline_text_mask uses: start_y = (height - text_height) // 2 + y_offset
        # So: args.smoke_above = (smoke_height - time_height) // 2 + time_y_offset
        time_y_offset = args.smoke_above - (smoke_height - time_height) // 2
        time_mask, time_chars = create_multiline_text_mask(time_lines, term_width, smoke_height,
                                                           y_offset=time_y_offset, x_offset=0)
        for y in range(smoke_height):
            for x in range(term_width):
                if time_mask[y][x]:
                    combined_mask[y][x] = True
                    combined_chars[y][x] = time_chars[y][x]

        # Add fortune mask - position after time with spacing
        # Fortune should start at: args.smoke_above + time_height + spacing
        fortune_y_offset = args.smoke_above + time_height + spacing - (smoke_height - fortune_height) // 2
        fortune_mask, fortune_chars = create_multiline_text_mask(fortune_lines, term_width, smoke_height,
                                                                 y_offset=fortune_y_offset, x_offset=0)
        for y in range(smoke_height):
            for x in range(term_width):
                if fortune_mask[y][x]:
                    combined_mask[y][x] = True
                    combined_chars[y][x] = fortune_chars[y][x]

        # Generate smoke field
        field = []
        for y in range(smoke_height):
            row = []
            for x in range(term_width):
                if combined_mask[y][x]:
                    density = -1.0  # Black out text areas
                else:
                    flow_y = y + turbulence(x * 0.5, y * 0.3) * 10
                    flow_x = x + turbulence(x * 0.3, y * 0.5) * 15
                    angle = turbulence(x * 0.1, y * 0.1) * math.pi * 2
                    swirl_x = flow_x + math.cos(angle) * 5
                    swirl_y = flow_y + math.sin(angle) * 5
                    density = turbulence(swirl_x, swirl_y)
                    density *= (1.0 - (y / smoke_height) * 0.7)
                row.append(density)
            field.append(row)

        # Render with system stats on the right
        text_data = {'mask': combined_mask, 'chars': combined_chars}
        smoke_lines = render_smoke(field, text_data)
        sys_stats = get_system_stats()
        print(add_system_stats_sidebar(smoke_lines, sys_stats))
        print()

        # Display system information
        sys_info = get_system_info()
        if sys_info:
            for line in sys_info:
                print(line)

        # Check for reboot required
        if check_reboot_required():
            print()
            print(f"{YELLOW}⚠️  SYSTEM REBOOT REQUIRED  ⚠️{RESET}")

if __name__ == "__main__":
    main()
