#include "vein.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define INPUT(x) (const uint8_t *)(x), strlen(x)
static unsigned long rss_kib(void) {
    FILE *f = fopen("/proc/self/status", "r");
    assert(f);
    unsigned long rss = 0;
    char line[256];
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "VmRSS: %lu kB", &rss) == 1) break;
    fclose(f);
    assert(rss > 0);
    return rss;
}

int main(int argc, char **argv) {
    assert(argc == 2);
    const char *path = argv[1];
    uint8_t out[512];
    const char *sql = "SELECT id,name,price FROM Item WHERE price >= ? ORDER BY price";
    const char *wanted = "{\"columns\":[\"id\",\"name\",\"price\"],\"rows\":[[7,\"book\",42]]}";
    const char *data = "{\"vertices\":[{\"id\":7,\"kind\":\"Item\",\"name\":\"book\","
                       "\"props\":\"{\\\"price\\\":42}\"}],\"edges\":[],\"unlinks\":[]}";
    const char *bad = "{\"vertices\":[{\"id\":9,\"kind\":\"Item\",\"name\":\"other\",\"props\":\"{}\"}],"
                      "\"edges\":[{\"src\":9,\"dst\":10,\"label\":\"Link\",\"props\":\"{}\"}],\"unlinks\":[]}";
    assert(vein_v1_version() == 1);
    assert(vein_v1_create(NULL, 0) == VEIN_INVALID);
    assert(vein_v1_create((const uint8_t *)"bad\0path", 8) == VEIN_INVALID);
    assert(vein_v1_get(INPUT(path), 7, NULL, 0) == VEIN_MISSING_STORE);
    assert(vein_v1_create(INPUT(path)) == VEIN_OK);
    assert(vein_v1_create(INPUT(path)) == VEIN_EXISTS);
    assert(vein_v1_batch(INPUT(path), INPUT("{")) == VEIN_INVALID);
    assert(vein_v1_batch(INPUT(path), INPUT(data)) == VEIN_OK);
    assert(vein_v1_batch(INPUT(path), INPUT(bad)) == VEIN_MISSING_VERTEX);
    assert(vein_v1_get(INPUT(path), 9, NULL, 0) == VEIN_NOT_FOUND);
    int64_t n = vein_v1_get(INPUT(path), 7, NULL, 0);
    assert(n > 1 && n < (int64_t)sizeof(out));
    memset(out, 0x71, sizeof(out));
    assert(vein_v1_get(INPUT(path), 7, out, (size_t)n - 1) == n);
    for (size_t i = 0; i < sizeof(out); i++) assert(out[i] == 0x71);
    assert(vein_v1_get(INPUT(path), 7, out, (size_t)n) == n);
    assert(out[n] == 0x71);
    out[n] = 0;
    assert(strstr((const char *)out, "book") != NULL);
    assert(vein_v1_query(INPUT(path), INPUT(sql), INPUT("[]"), out, sizeof(out)) == VEIN_INVALID);
    assert(vein_v1_query(INPUT(path), INPUT(sql), INPUT("[4.2]"), out, sizeof(out)) == VEIN_INVALID);
    n = vein_v1_query(INPUT(path), INPUT(sql), INPUT("[42]"), out, sizeof(out));
    assert(n == (int64_t)strlen(wanted));
    assert(memcmp(out, wanted, (size_t)n) == 0);
    puts("C ABI v1 checks passed");
    int64_t h = vein_v2_open(INPUT(path));
    assert(h > 0);
    assert(vein_v2_open(INPUT(path)) == VEIN_LOCKED);
#define ACTION(op) vein_v2_call(h, op, 0, NULL, 0, NULL, 0, NULL, 0)
    assert(vein_v2_call(h, VEIN_RESERVE_WRITES, 4096, NULL, 0, NULL, 0, NULL, 0) == 1);
    assert(ACTION(VEIN_BEGIN) == 1);
    assert(vein_v2_call(h, VEIN_STAGE, 0, INPUT(bad), NULL, 0, NULL, 0) == 1);
    assert(ACTION(VEIN_COMMIT) == VEIN_MISSING_VERTEX);
    assert(ACTION(VEIN_ROLLBACK) == 1);
    n = vein_v2_call(h, VEIN_QUERY, 0, INPUT(sql), INPUT("[42]"), NULL, 0);
    assert(n == (int64_t)strlen(wanted));
    assert(vein_v2_call(h, VEIN_COPY, 0, NULL, 0, NULL, 0, out, sizeof out) == n);
    assert(memcmp(out, wanted, (size_t)n) == 0);
    assert(ACTION(VEIN_COPY) == VEIN_INVALID);
    int64_t a = ACTION(VEIN_TX_BEGIN), b = ACTION(VEIN_TX_BEGIN);
    assert(a > 0 && b > 0 && a != b);
    assert(vein_v2_call(h, VEIN_TX_GET, a, INPUT("7"), NULL, 0, out, sizeof out) > 0);
    assert(vein_v2_call(h, VEIN_TX_GET, b, INPUT("18446744073709551616"), NULL, 0, NULL, 0) == VEIN_INVALID);
    assert(vein_v2_call(h, VEIN_TX_STAGE, a, INPUT(data), NULL, 0, NULL, 0) == 1);
    assert(vein_v2_call(h, VEIN_TX_COMMIT, a, NULL, 0, NULL, 0, NULL, 0) == 1);
    assert(vein_v2_call(h, VEIN_TX_ROLLBACK, b, NULL, 0, NULL, 0, NULL, 0) == 1);
    unsigned long before = rss_kib();
    for (int i = 0; i < 64; ++i) {
        int64_t token = ACTION(VEIN_TX_BEGIN);
        assert(token > 0);
        assert(vein_v2_call(h, VEIN_TX_GET, token, INPUT("7"), NULL, 0, out, sizeof out) > 0);
    }
    assert(ACTION(VEIN_TX_BEGIN) == VEIN_LIMIT);
    unsigned long active = rss_kib();
    printf("C ABI small store RSS %lu KiB before and %lu KiB with 64 open point transactions\n", before, active);
    assert(active < 16 * 1024);
    assert(ACTION(VEIN_CLOSE) == 1);
    assert(ACTION(VEIN_CLOSE) == VEIN_INVALID);
    puts("C ABI v2 checks passed");
    return 0;
}
