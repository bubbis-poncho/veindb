// Independent top-100 oracle. Inputs fit signed 16 bits, sums use 64 bits.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

using Row = std::vector<int16_t>;
using Score = std::pair<double, int>;

Row generate(int id, int dimensions, std::string shape, int seed) {
    const int count = shape == "skew" && id % 5 ? 32 : 512;
    const int cluster = (int64_t(id) * 7919) % count;
    int64_t x = id + 1 + seed, a = cluster + 1 + seed, b = (cluster + 1) % count + 1 + seed;
    Row row(dimensions);
    for (auto& value : row) {
        x = x * 48271 % 2147483647;
        a = a * 16807 % 2147483647;
        b = b * 16807 % 2147483647;
        value = x % 127 - 63;
        if (shape != "uniform") value += (shape == "near" ? 128 : 2) * (a % 127 - 63);
        if (shape == "overlap") value += b % 127 - 63;
    }
    return row;
}

int64_t dot(const Row& a, const Row& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), int64_t(0));
}

int main(int argc, char **argv) {
    if (argc != 6) return 2;
    const int n = std::stoi(argv[2]), d = std::stoi(argv[3]), q = std::stoi(argv[4]), seed = std::stoi(argv[5]);
    if (n < 100 || n > 1000000 || d < 1 || d > 1536 || q < 1 || q > 100000 || seed < 0 || seed > 100000000) return 2;
    std::vector<Row> docs;
    std::vector<double> norms;
    for (int id = 0; id < n; ++id) {
        docs.push_back(generate(id, d, argv[1], seed));
        norms.push_back(std::sqrt(dot(docs.back(), docs.back())));
    }
    std::vector<Score> ranking(n);
    for (int i = 0; i < q; ++i) {
        const auto query = generate(n + i, d, argv[1], seed);
        for (int j = 0; j < n; ++j) ranking[j] = {-dot(docs[j], query) / norms[j], j};
        std::partial_sort(ranking.begin(), ranking.begin() + 100, ranking.end());
        for (int j = 0; j < 100; ++j) std::cout << ranking[j].second << (j == 99 ? '\n' : ' ');
    }
}
