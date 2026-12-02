#include "Vconsole_system.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <set>

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3) return 2;
    if (argc == 3 && std::strcmp(argv[2], "--extended") != 0) return 2;
    const int target_frames = argc == 3 ? 120 : 9;
    Verilated::commandArgs(argc, argv);
    std::array<unsigned char, 65536> prg{};
    std::array<unsigned char, 8192> chr{};
    std::array<bool, 8192> written{};
    std::array<int, 256 * 240> picture{};
    std::ifstream file(argv[1], std::ios::binary);
    if (!file.read(reinterpret_cast<char *>(prg.data()), prg.size())) return 3;
    picture.fill(-1);
    Vconsole_system chip;
    int frames = 0;
    int repeated_done = 0;
    int invalid_coordinates = 0;
    int duplicate_pixels = 0;
    bool previous_done = false;
    for (int cycle = 0; cycle < target_frames * 110000 && frames < target_frames; ++cycle) {
        chip.rst_n = cycle >= 16;
        chip.clk = 0;
        chip.eval();
        chip.prg_data = prg[chip.prg_addr];
        chip.chr_rd_data = chr[chip.chr_addr];
        chip.eval();
        if (chip.rst_n && chip.chr_wr_en) {
            chr[chip.chr_addr] = chip.chr_wr_data;
            written[chip.chr_addr] = true;
        }
        chip.clk = 1;
        chip.eval();
        if (!chip.rst_n) continue;
        if (chip.pixel_valid) {
            if (chip.pixel_x >= 256 || chip.pixel_y >= 240) {
                ++invalid_coordinates;
            } else {
                int &v = picture[256 * chip.pixel_y + chip.pixel_x];
                if (v != -1) ++duplicate_pixels;
                v = chip.pixel_color;
            }
        }
        if (chip.frame_done) {
            if (previous_done) ++repeated_done;
            ++frames;
            if (frames == 9 || frames == 60 || frames == 120) {
                std::set<int> distinct(picture.begin(), picture.end());
                distinct.erase(-1);
                int missing = std::count(picture.begin(), picture.end(), -1);
                int expected_color = std::count(picture.begin(), picture.end(), 0x21);
                std::printf("frame=%d missing=%d duplicate=%d colors=%zu color21=%d sample=%02x invalid=%d wide_frame_pulses=%d\n",
                            frames, missing, duplicate_pixels, distinct.size(), expected_color,
                            picture[100 * 256 + 100], invalid_coordinates, repeated_done);
                if (argc == 3) {
                    char filename[40];
                    std::snprintf(filename, sizeof(filename), "frame-%03d.palette", frames);
                    std::ofstream raw(filename, std::ios::binary);
                    for (int color : picture) raw.put(static_cast<char>(color));
                    if (!raw) return 4;
                }
            }
            picture.fill(-1);
            duplicate_pixels = 0;
        }
        previous_done = chip.frame_done;
    }
    std::printf("frames=%d", frames);
    for (int address : {0x100, 0x1000, 0x101, 0x102, 0x103, 0x104, 0x105, 0x106}) {
        if (written[address]) std::printf(" %04x=%02x", address, chr[address]);
        else std::printf(" %04x=unwritten", address);
    }
    std::puts("");
    chip.final();
    return frames == target_frames ? 0 : 1;
}
