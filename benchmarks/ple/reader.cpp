// Link against Strata's CPU reader built for q4_lite. No model output or rows are printed.
#include "strata/kernels/ngram.hpp"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

using namespace strata::kernels;
using Clock = std::chrono::steady_clock;

int main(int argc, char **argv) {
    static_assert(NG_N_EMBD == 2048 && PLE_N_HEADS == 16);
    if (argc != 3) return 2;
    const std::string mode(argv[2]);
    PleIoOptions options;
    if (mode == "direct") options.mode = PleIo::Direct;
    else if (mode == "mmap" || mode == "ram") options.mode = PleIo::Mmap;
    else return 2;
    options.lock = mode == "ram";
    PleTable table;
    std::string err;
    if (!table.open(argv[1], err, options) || table.locked() != options.lock) {
        std::fprintf(stderr, "Table open or requested lock failed: %s\n", err.c_str());
        return 3;
    }
    std::mt19937 rng(42);
    for (int width : {1, 6, 256}) {
        const int count = width == 256 ? 32 : 512;
        std::vector<uint32_t> rows(width * PLE_N_HEADS * count);
        for (auto &r : rows) r = uint32_t(rng() % table.rows());
        std::vector<float> out(width * NG_N_EMBD);
        for (int pass = 1; pass <= 2; ++pass) {
            std::vector<double> times;
            uint64_t checksum = 0;
            for (int i = 0; i < count; ++i) {
                auto t0 = Clock::now();
                if (!table.gather_batch(rows.data() + width * PLE_N_HEADS * i, width, out.data(), err)) {
                    std::fprintf(stderr, "Gather failed: %s\n", err.c_str());
                    return 4;
                }
                times.push_back(std::chrono::duration<double, std::micro>(Clock::now()-t0).count());
                for (float x : out) {
                    uint32_t v;
                    std::memcpy(&v, &x, sizeof(v));
                    checksum = checksum * 65599 + v;
                }
            }
            std::sort(times.begin(), times.end());
            std::printf("%s,%d,%d,%d,%.3f,%.3f,%016llx\n", argv[2], width, pass, count,
                        times[count/2], times[(95*count-1)/100], (unsigned long long)checksum);
        }
    }
    return 0;
}
