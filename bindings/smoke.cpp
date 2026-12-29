#include "vein.hpp"
#include <cassert>
#include <iostream>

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
    std::cout << "C++ ABI v2 checks passed\n";
}
