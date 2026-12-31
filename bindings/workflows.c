#include "vein.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define INPUT(x) (const uint8_t *)(x), strlen(x)
static void read_fixture(const char *name, const char *suffix, char *out, size_t size) {
    char path[4096];
    int n = snprintf(path, sizeof path, "%s/%s.%s", getenv("VEIN_FIXTURES"), name, suffix);
    assert(n > 0 && n < (int)sizeof path);
    FILE *f = fopen(path, "rb");
    assert(f);
    size_t bytes = fread(out, 1, size, f);
    assert(bytes > 0 && bytes < size && feof(f));
    out[bytes] = 0;
    fclose(f);
}

static void fixture(const char *name, char *out, size_t size) {
    read_fixture(name, "json", out, size);
}

// Always exercise the size/COPY sequence, including for mutating requests.
static const char *request(uint64_t h, uint64_t op, uint64_t arg,
                           const char *input, const char *args) {
    static uint8_t result[8192];
    int64_t n = vein_v2_call(h, op, arg, INPUT(input), INPUT(args), NULL, 0);
    assert(n > 0 && (size_t)n < sizeof result);
    assert(vein_v2_call(h, VEIN_COPY, 0, NULL, 0, NULL, 0, result, sizeof result) == n);
    result[n] = 0;
    return (const char *)result;
}

int main(int argc, char **argv) {
    assert(argc == 2 && getenv("VEIN_FIXTURES"));
    char a[4096], b[4096];
    fixture("seed", a, sizeof a);
    assert(vein_v1_create(INPUT(argv[1])) == VEIN_OK);
    assert(vein_v1_batch(INPUT(argv[1]), INPUT(a)) == VEIN_OK);
    int64_t h = vein_v2_open(INPUT(argv[1]));
    assert(h > 0);
    assert(!strcmp(request(h, VEIN_NAME_SNAPSHOT, 0, "base", ""), "2"));
    assert(!strcmp(request(h, VEIN_BRANCH, 0, "draft", "base"), "2"));
    fixture("edit", a, sizeof a);
    assert(!strcmp(request(h, VEIN_EDIT_BRANCH, 0, "draft", a), "2"));
    assert(strstr(request(h, VEIN_DIFF, 0, "draft", ""), "corrected"));
    fixture("lexical", b, sizeof b);
    assert(!strcmp(request(h, VEIN_LEXICAL_SEARCH, 0, b, ""), "[]"));
    assert(vein_v2_call(h, VEIN_LEXICAL_SEARCH, UINT64_MAX, INPUT(b), NULL, 0, NULL, 0) == VEIN_INVALID);
    assert(vein_v2_call(h, VEIN_LEXICAL_SEARCH, 0, INPUT(b), INPUT("{}"), NULL, 0) == VEIN_INVALID);
    fixture("hybrid", a, sizeof a);
    fixture("values", b, sizeof b);
    const char *row = strstr(request(h, VEIN_HYBRID, 0, a, b), "[[102,\"corrected\",");
    double score, second;
    int consumed = 0;
    assert(row && sscanf(row, "[[102,\"corrected\",%lf],[101,\"original\",%lf]]}%n",
                         &score, &second, &consumed) == 2);
    assert(consumed > 0 && row[consumed] == 0);
    assert(score > 0.999999999 && score < 1.000000001);
    assert(second > 0.799999999 && second < 0.800000001);
    fixture("small_watch", a, sizeof a);
    assert(vein_v2_call(h, VEIN_WATCH, 0, INPUT(a), INPUT("[]"), NULL, 0) == VEIN_LIMIT);
    fixture("ranked", a, sizeof a);
    const char *seed = request(h, VEIN_WATCH, 0, a, "[]");
    uint64_t token;
    assert(strstr(seed, "original") && sscanf(seed, "{\"token\":%" SCNu64, &token) == 1);
    fixture("small_join", a, sizeof a);
    assert(vein_v2_call(h, VEIN_WATCH, 0, INPUT(a), INPUT("[1]"), NULL, 0) == VEIN_LIMIT);
    fixture("join", a, sizeof a);
    seed = request(h, VEIN_WATCH, 0, a, "[1]");
    uint64_t joined;
    assert(sscanf(seed, "{\"token\":%" SCNu64, &joined) == 1 && joined != token);
    assert(strstr(seed, "\"initial\":[{\"key\":\"west\",\"total\":{\"count\":1,\"sum\":1}}]"));
    uint64_t counts, trails;
    fixture("count_join", a, sizeof a);
    seed = request(h, VEIN_WATCH, 0, a, "[1]");
    assert(sscanf(seed, "{\"token\":%" SCNu64, &counts) == 1 && strstr(seed, "\"initial\":1}"));
    fixture("trails", a, sizeof a);
    seed = request(h, VEIN_WATCH, 0, a, "[92]");
    assert(sscanf(seed, "{\"token\":%" SCNu64, &trails) == 1 && strstr(seed, "\"initial\":0}"));
    assert(!strcmp(request(h, VEIN_MERGE, 0, "draft", ""), "3"));
    read_fixture("shared", "sql", a, sizeof a);
    fixture("shared_rows", b, sizeof b);
    assert(!strcmp(request(h, VEIN_QUERY, 0, a, "[92,91]"), b));
    read_fixture("grouped", "sql", a, sizeof a);
    fixture("grouped_rows", b, sizeof b);
    assert(!strcmp(request(h, VEIN_QUERY, 0, a, "[1]"), b));
    fixture("count_page", a, sizeof a);
    assert(!strcmp(request(h, VEIN_POLL, counts, "1", ""), a));
    fixture("trail_page", a, sizeof a);
    assert(!strcmp(request(h, VEIN_POLL, trails, "1", ""), a));
    assert(!strcmp(request(h, VEIN_UNWATCH, counts, "", ""), "true"));
    assert(!strcmp(request(h, VEIN_UNWATCH, trails, "", ""), "true"));
    fixture("join_page", a, sizeof a);
    assert(!strcmp(request(h, VEIN_POLL, joined, "1", ""), a));
    assert(!strcmp(request(h, VEIN_UNWATCH, joined, "", ""), "true"));
    fixture("limited_text", a, sizeof a);
    assert(vein_v2_call(h, VEIN_LEXICAL_SEARCH, 0, INPUT(a), NULL, 0, NULL, 0) == VEIN_LIMIT);
    fixture("lexical", a, sizeof a);
    const char *hits = request(h, VEIN_LEXICAL_SEARCH, 0, a, "");
    assert(strstr(hits, "[{\"id\":102,") && strstr(hits, "\"text\":\"blue\""));
    assert(vein_v2_call(h, VEIN_POLL, token, INPUT("0"), NULL, 0, NULL, 0) == VEIN_INVALID);
    assert(strstr(request(h, VEIN_POLL, token, "1", ""), "corrected"));
    assert(!strcmp(request(h, VEIN_UNWATCH, token, "", ""), "true"));
    assert(vein_v2_call(h, VEIN_POLL, token, INPUT("1"), NULL, 0, NULL, 0) == VEIN_INVALID);
    assert(strstr(request(h, VEIN_CHANGES, 2, "1", ""), "corrected"));
    assert(strstr(request(h, VEIN_STORAGE_STATS, 0, "", ""), "descriptor_budget"));
    assert(strstr(request(h, VEIN_AS_OF, 2, "101", ""), "original"));
    fixture("memory", a, sizeof a);
    assert(!strcmp(request(h, VEIN_REMEMBER, 0, a, ""), "4"));
    fixture("recall", a, sizeof a);
    assert(strstr(request(h, VEIN_RECALL, 0, a, ""), "atlas"));
    assert(vein_v2_call(h, VEIN_CLOSE, 0, NULL, 0, NULL, 0, NULL, 0) == 1);
    h = vein_v2_open(INPUT(argv[1]));
    assert(h > 0);
    assert(strstr(request(h, VEIN_CHANGES, 2, "1", ""), "corrected"));
    fixture("reject", a, sizeof a);
    assert(!strcmp(request(h, VEIN_BRANCH, 0, "reject", "base"), "4"));
    assert(!strcmp(request(h, VEIN_EDIT_BRANCH, 0, "reject", a), "4"));
    assert(vein_v2_call(h, VEIN_MERGE, 0, INPUT("reject"), NULL, 0, NULL, 0) == VEIN_CONFLICT);
    assert(strstr(request(h, VEIN_DIFF, 0, "reject", ""), "rival"));
    assert(!strcmp(request(h, VEIN_DISCARD, 0, "reject", ""), "4"));
    assert(!strcmp(request(h, VEIN_DISCARD, 0, "base", ""), "4"));
    assert(!strcmp(request(h, VEIN_RETAIN, 3, "", ""), "4"));
    assert(vein_v2_call(h, VEIN_CHANGES, 2, INPUT("1"), NULL, 0, NULL, 0) == VEIN_CONFLICT);
    assert(strstr(request(h, VEIN_CHANGES, 3, "1", ""), "atlas"));
    fixture("ranked", a, sizeof a);
    seed = request(h, VEIN_WATCH, 0, a, "[]");
    assert(strstr(seed, "\"revision\":4,") && strstr(seed, "\"initial\":[{\"id\":102,"));
    assert(sscanf(seed, "{\"token\":%" SCNu64, &token) == 1);
    assert(!strcmp(request(h, VEIN_UNWATCH, token, "", ""), "true"));
    fixture("limited", a, sizeof a);
    assert(vein_v2_call(h, VEIN_VECTOR_SEARCH, 0, INPUT(a), NULL, 0, NULL, 0) == VEIN_LIMIT);
    fixture("vector", a, sizeof a);
    assert(strstr(request(h, VEIN_VECTOR_SEARCH, 0, a, ""), "\"cached\":false,\"hits\":[{\"id\":101,"));
    assert(strstr(request(h, VEIN_VECTOR_SEARCH, 0, a, ""), "\"cached\":true"));
    fixture("groups", b, sizeof b);
    assert(!strcmp(request(h, VEIN_APPEND_GROUPS, 0, b, ""), "6"));
    assert(strstr(request(h, VEIN_VECTOR_SEARCH, 0, a, ""), "\"cached\":false,\"hits\":[{\"id\":2001,"));
    assert(strstr(request(h, VEIN_MAINTAIN, 0, "", ""), "\"auto_compact_faults\":0"));
    assert(vein_v2_call(h, VEIN_CLOSE, 0, NULL, 0, NULL, 0, NULL, 0) == 1);
    puts("C workflow checks passed");
    return 0;
}
