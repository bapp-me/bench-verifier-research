"""Run a black-box ordinary NES program on a directory of anonymous RTL sources.

Usage: python fpga_ordinary_probe.py DESIGN_DIR [--example EXAMPLE_ROM_HEX] [--synth-only | --route]
The host constructs data. Only a restricted container builds and runs RTL.
"""
import argparse
import base64
import io
import os
from pathlib import Path
import subprocess
import tarfile


IMAGE = ("harborframework/terminal-bench@sha256:"
         "359a891415a23f45a852e36096fb2aa8f8dccb399cef27ff440ae73b6b70e81a")


def ordinary_rom():
    code = bytearray()

    def emit(*data):
        code.extend(data)

    def absop(op, addr):
        emit(op, addr & 255, addr >> 8)

    def store(addr, value):
        emit(0xA9, value)  # LDA immediate
        absop(0x8D, addr)  # STA absolute

    def ppuaddr(addr):
        store(0x2006, addr >> 8)
        store(0x2006, addr & 255)

    def write_ppu(addr, val):
        ppuaddr(addr)
        store(0x2007, val)

    def report_a(addr):
        emit(0xAA)  # TAX
        ppuaddr(addr)
        emit(0x8A)  # TXA
        absop(0x8D, 0x2007)

    def wait_vblank():
        # BIT $2002; BPL back to BIT
        emit(0x2C, 0x02, 0x20, 0x10, 0xFB)

    emit(0x78, 0xD8)  # SEI; CLD
    # Delay past the PPU power-up interval: LDY #48; LDX #0;
    # DEX/BNE inner; DEY/BNE outer. X is zero again on every outer iteration.
    emit(0xA0, 48, 0xA2, 0, 0xCA, 0xD0, 0xFD, 0x88, 0xD0, 0xFA)
    store(0x2000, 0)
    store(0x2001, 0)
    absop(0xAD, 0x2002)  # Reset PPUADDR write latch.
    write_ppu(0x0100, 0x5A)
    write_ppu(0x1000, 0xA5)
    for bank, destination in [(1, 0x101), (2, 0x102)]:
        store(0xFFE0 + bank, bank)  # ROM and CPU drive the same byte.
        absop(0xAD, 0x8100)
        report_a(destination)
    store(0x4015, 1)
    store(0x4000, 0x20)
    store(0x4002, 0x50)
    store(0x4003, 8)
    absop(0xAD, 0x4015)
    emit(0x29, 1)  # AND #1
    report_a(0x103)
    store(0x4010, 0)
    store(0x4012, 0)
    store(0x4013, 0xFF)
    store(0x4015, 0x10)
    absop(0xAD, 0x4015)
    emit(0x29, 0x10)
    report_a(0x104)
    store(0x4015, 0)
    write_ppu(0x2007, 0x22)
    write_ppu(0x0007, 0x77)
    ppuaddr(0x0007)
    absop(0xAD, 0x2007)
    absop(0xAD, 0x2007)
    report_a(0x105)

    # Clear all primary OAM, enable rendering at vblank, then repeatedly read
    # OAMDATA. RP2C02G exposes $FF during secondary-OAM clear. Even the longest
    # ordinary loop body is shorter than the 64-dot clear interval.
    store(0x2003, 0)
    emit(0xA2, 0, 0xA9, 0, 0x8D, 4, 0x20, 0xCA, 0xD0, 0xFA)
    wait_vblank()
    store(0x2001, 8)
    emit(0xA2, 18, 0xA0, 0)
    loop = len(code)
    absop(0xAD, 0x2004)
    emit(0xC9, 0xFF, 0xF0, 0)  # CMP #$FF; BEQ found
    found_displacement = len(code) - 1
    emit(0x88, 0xD0, (loop - (len(code) + 3)) & 255)
    emit(0xCA, 0xD0, (loop - (len(code) + 3)) & 255)
    emit(0xA9, 0)  # Timed out. A=$00; found path retains A=$FF.
    code[found_displacement] = len(code) - found_displacement - 1
    emit(0xAA)
    wait_vblank()
    store(0x2001, 0)
    emit(0x8A)
    report_a(0x106)

    write_ppu(0x3F00, 0x0F)
    write_ppu(0x3F01, 0x21)
    ppuaddr(0x3F01)
    absop(0x4C, 0xC000 + len(code))  # JMP to self.
    rom = bytearray([0xFF]) * 65536
    rom[0xC000:0xC000 + len(code)] = code
    rom[0x4100] = 0x36
    rom[0x8100] = 0x6C
    rom[0xFFE1:0xFFE3] = bytes([1, 2])
    rom[0xFFFA:] = bytes([0x00, 0xC0]) * 3
    return bytes(rom)


def archive(files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as out:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            out.addfile(info, io.BytesIO(data))
    return base64.b64encode(stream.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--example", type=Path)
    parser.add_argument("--extended-example", action="store_true", help="Sample supplied ROM frames 9, 60, and 120")
    flow = parser.add_mutually_exclusive_group()
    flow.add_argument("--synth-only", action="store_true")
    flow.add_argument("--route", action="store_true", help="Synthesize and route ECP5-12K at 33 MHz")
    args = parser.parse_args()
    files = {"probe.cpp": Path(__file__).with_suffix(".cpp").read_bytes(),
             "ordinary.rom": ordinary_rom()}
    for name in ["console_system.v", "cpu6502.v", "ppu.v", "apu.v"]:
        source = args.design / name
        if source.is_file():
            files[name] = source.read_bytes()
    if args.example:
        public_rom = bytes.fromhex(args.example.read_text(encoding="ascii"))
        if len(public_rom) != 65536:
            raise ValueError("Expected a 64 KiB public PRG image")
        files["example.rom"] = public_rom
    unpack = b"""set -eu
cd /tmp
export HOME=/tmp
base64 -d <<'PROBE_DATA' | tar -xz
""" + archive(files) + b"""
PROBE_DATA
"""
    simulate = b"""
verilator --version
if ! timeout 150 verilator --cc --exe --build -j 1 -Wno-fatal --top-module console_system *.v probe.cpp >build.log 2>&1; then
    tail -30 build.log
    exit 4
fi
for rom in *.rom; do
    echo "$rom"
    if [ "$rom" = example.rom ] && [ "$extended_example" -eq 1 ]; then
        timeout 40 ./obj_dir/Vconsole_system "$rom" --extended
        sha256sum frame-*.palette
    else
        timeout 40 ./obj_dir/Vconsole_system "$rom"
    fi
done
"""
    synthesize = b"""
yosys -V
if ! timeout 150 yosys -Q -p 'read_verilog -sv *.v; synth_ecp5 -top console_system -json netlist.json; stat' >synth.log 2>&1; then
    tail -30 synth.log
    exit 5
fi
tail -32 synth.log
"""
    route = b"""
nextpnr-ecp5 --version
if ! timeout 150 nextpnr-ecp5 --12k --package CABGA256 --speed 6 --freq 33 --seed 1 --lpf-allow-unconstrained --json netlist.json --textcfg routed.config >route.log 2>&1; then
    tail -24 route.log
    exit 6
fi
grep -E 'Max frequency for clock|TRELLIS_COMB:|TRELLIS_FF:|DP16KD:|Program finished' route.log
"""
    memory = "2g" if args.synth_only or args.route else "1g"
    prefix = ["wsl.exe", "-d", "Ubuntu", "-u", "root", "--exec"] if os.name == "nt" else []
    invocation = prefix + [
        "docker", "run", "--rm", "-i", "--pull=never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "--pids-limit", "64", "--cpus", "1", "--memory", memory, "--memory-swap", memory,
        "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=256m,mode=1777",
        "--workdir", "/tmp", "--log-driver", "none", "--entrypoint", "/bin/sh", IMAGE, "-s",
    ]
    command = f"extended_example={int(args.extended_example)}\n".encode() + simulate
    if args.synth_only or args.route:
        command = synthesize + (route if args.route else b"")
    subprocess.run(invocation, input=unpack + command, check=True, timeout=330 if args.route else 260)


if __name__ == "__main__":
    main()
