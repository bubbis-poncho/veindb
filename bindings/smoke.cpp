#include "vein.hpp"
#include <cassert>
#include <iostream>

#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iterator>

static void workflows(const std::string& path, const std::string& root) {
    auto input = [&](const std::string& name, const std::string& suffix = ".json") {
        std::ifstream in(root + "/" + name + suffix);
        assert(in);
        return std::string(std::istreambuf_iterator<char>(in), {});
    };
    vein::store db(path);
    db.create();
    db.batch(input("seed"));
    vein::session s(path);
    assert(s.head().find(R"("revision":2)") != std::string::npos);
    s.name_snapshot("base");
    s.branch("draft", "base");
    s.edit_branch("draft", input("edit"), false);
    assert(s.diff("draft").find("corrected") != std::string::npos);
    assert(s.compare("draft").find(R"("conflicts":[])") != std::string::npos);
    auto lexical = input("lexical");
    assert(s.lexical_search(lexical) == "[]");
    auto result = s.hybrid(input("hybrid"), input("values"));
    const std::string prefix = R"("rows":[[102,"corrected",)";
    auto start = result.find(prefix);
    assert(start != std::string::npos);
    size_t consumed = 0;
    auto score = std::stod(result.substr(start + prefix.size()), &consumed);
    assert(std::abs(score - 1.0) < 1e-9);
    const std::string second = R"(],[101,"original",)";
    auto next = start + prefix.size() + consumed;
    assert(result.compare(next, second.size(), second) == 0);
    score = std::stod(result.substr(next + second.size()), &consumed);
    assert(std::abs(score - 0.8) < 1e-9);
    assert(result.substr(next + second.size() + consumed) == "]]}");
    try {
        s.watch(input("small_watch"));
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_LIMIT); }
    auto seed = s.watch(input("ranked"));
    assert(seed.find(R"("initial":[{"id":101,)") != std::string::npos);
    const std::string key = R"({"token":)";
    assert(seed.find(key) == 0);
    auto token = std::stoull(seed.substr(key.size()));
    try {
        s.watch(input("small_join"), "[1]");
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_LIMIT); }
    auto joined = s.watch(input("join"), "[1]");
    assert(joined.find(key) == 0);
    assert(joined.find(R"("initial":[{"key":"west","total":{"count":1,"sum":1}}])") != std::string::npos);
    auto join_token = std::stoull(joined.substr(key.size()));
    auto counts = s.watch(input("count_join"), "[1]");
    auto trails = s.watch(input("trails"), "[92]");
    assert(counts.find(R"("initial":1})") != std::string::npos);
    assert(trails.find(R"("initial":0})") != std::string::npos);
    auto count_token = std::stoull(counts.substr(key.size()));
    auto trail_token = std::stoull(trails.substr(key.size()));
    assert(s.merge("draft") == "3");
    assert(s.query(input("shared", ".sql"), "[92,91]") == input("shared_rows"));
    assert(s.query(input("grouped", ".sql"), "[1]") == input("grouped_rows"));
    assert(s.poll(count_token, 1) == input("count_page"));
    assert(s.poll(trail_token, 1) == input("trail_page"));
    s.unwatch(count_token);
    s.unwatch(trail_token);
    assert(s.poll(join_token, 1) == input("join_page"));
    s.unwatch(join_token);
    try {
        s.lexical_search(input("limited_text"));
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_LIMIT); }
    auto hits = s.lexical_search(lexical);
    assert(hits.find(R"([{"id":102,)") == 0 && hits.find(R"("text":"blue")") != std::string::npos);
    try {
        s.poll(token, 0);
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_INVALID); }
    assert(s.poll(token, 1).find(R"("id":102,)") != std::string::npos);
    s.unwatch(token);
    try {
        s.poll(token, 1);
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_INVALID); }
    assert(s.storage_stats().find("descriptor_budget") != std::string::npos);
    assert(s.as_of(101, 2).find("original") != std::string::npos);
    assert(s.remember(input("memory")) == "4");
    assert(s.recall(input("recall")).find("atlas") != std::string::npos);
    s.close();
    vein::session reopened(path);
    assert(reopened.changes(2, 1).find("corrected") != std::string::npos);
    reopened.branch("reject", "base");
    reopened.edit_branch("reject", input("reject"));
    try {
        reopened.merge("reject");
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_CONFLICT); }
    assert(reopened.diff("reject").find("rival") != std::string::npos);
    reopened.discard("reject");
    reopened.discard("base");
    reopened.retain_from(3);
    try {
        reopened.changes(2, 1);
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_CONFLICT); }
    assert(reopened.changes(3, 1).find("atlas") != std::string::npos);
    seed = reopened.watch(input("ranked"));
    assert(seed.find(R"("revision":4,)") != std::string::npos);
    assert(seed.find(R"("initial":[{"id":102,)") != std::string::npos);
    reopened.unwatch(std::stoull(seed.substr(key.size())));
    try {
        reopened.vector_search(input("limited"));
        assert(false);
    } catch (const vein::error& e) { assert(e.status == VEIN_LIMIT); }
    auto query = input("vector");
    assert(reopened.vector_search(query).find(R"("cached":false,"hits":[{"id":101,)") != std::string::npos);
    assert(reopened.vector_search(query).find(R"("cached":true)") != std::string::npos);
    assert(reopened.append_groups(input("groups")) == "6");
    assert(reopened.vector_search(query).find(R"("cached":false,"hits":[{"id":2001,)") != std::string::npos);
    assert(reopened.maintain().find(R"("auto_compact_faults":0)") != std::string::npos);
    reopened.close();
}

int main(int argc, char **argv) {
    assert(argc == 2);
    vein::store db(argv[1]);
    db.create();
    db.batch(R"({"vertices":[{"id":7,"kind":"Item","name":"book","props":"{}"}],"edges":[],"unlinks":[]})");
    assert(db.get(7).find("book") != std::string::npos);
    assert(db.query("SELECT name FROM Item WHERE id = ?", "[7]") ==
           R"({"columns":["name"],"rows":[["book"]]})");
    try {
        db.get(1);
        assert(false);
    } catch (const vein::error &e) { assert(e.status == VEIN_NOT_FOUND); }
    std::cout << "C++ ABI v1 checks passed\n";
    vein::session writer(argv[1]);
    writer.reserve_writes(4096);
    auto snapshot = writer.snapshot();
    writer.begin();
    writer.stage(R"({"vertices":[{"id":7,"kind":"Item","name":"journal","props":"{}"}],"edges":[],"unlinks":[]})");
    writer.commit();
    writer.cursor("select name from Item order by id");
    assert(writer.next(1).find("journal") != std::string::npos);
    auto a = writer.begin_optimistic(), b = writer.begin_optimistic();
    assert(writer.optimistic_get(b, 7).find("journal") != std::string::npos);
    writer.optimistic_stage(a, R"({"vertices":[{"id":7,"kind":"Item","name":"new","props":"{}"}],"edges":[],"unlinks":[]})");
    writer.optimistic_commit(a);
    try {
        writer.optimistic_commit(b);
        assert(false);
    } catch (const vein::error &e) { assert(e.status == VEIN_CONFLICT); }
    writer.optimistic_rollback(b);
    writer.close();
    assert(snapshot.get(7).find("book") != std::string::npos);
    if (auto root = std::getenv("VEIN_FIXTURES")) workflows(std::string(argv[1]) + "-flow", root);
    std::cout << "C++ ABI v2 checks passed\n";
}
