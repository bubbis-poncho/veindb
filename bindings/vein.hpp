#ifndef VEIN_V1_HPP
#define VEIN_V1_HPP
#include "vein.h"
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <mutex>

namespace vein {
class error : public std::runtime_error {
public:
    const int64_t status;
    explicit error(int64_t s) : std::runtime_error("VeinDB status " + std::to_string(s)), status(s) {}
};

class store {
    std::string path_;
    static const uint8_t* bytes(std::string_view s) {
        return reinterpret_cast<const uint8_t*>(s.data());
    }
    static void check(int64_t n) {
        if (n <= 0) throw error(n);
    }
    template<class Read>
    static std::string read(Read call) {
        std::string out(512, '\0');
        for (unsigned attempt = 0; attempt < 4; ++attempt) {
            auto n = call(reinterpret_cast<uint8_t*>(out.data()), out.size());
            check(n);
            if (static_cast<uint64_t>(n) <= out.size()) {
                out.resize(static_cast<size_t>(n));
                return out;
            }
            if (n > 128 * 1024 * 1024) throw error(VEIN_LIMIT);
            out.resize(static_cast<size_t>(n));
        }
        throw error(VEIN_CONFLICT);
    }
public:
    explicit store(std::string path) : path_(std::move(path)) {
        if (vein_v1_version() != 1) throw std::runtime_error("unsupported VeinDB ABI");
    }
    void create() const {
        check(vein_v1_create(bytes(path_), path_.size()));
    }
    void batch(std::string_view data) const {
        check(vein_v1_batch(bytes(path_), path_.size(), bytes(data), data.size()));
    }
    std::string get(uint64_t id) const {
        return read([&](uint8_t *out, size_t cap) {
            return vein_v1_get(bytes(path_), path_.size(), id, out, cap);
        });
    }
    std::string query(std::string_view sql, std::string_view args = "[]") const {
        return read([&](uint8_t *out, size_t cap) {
            return vein_v1_query(bytes(path_), path_.size(), bytes(sql), sql.size(),
                                  bytes(args), args.size(), out, cap);
        });
    }
};

// Move-only owner. Use separate snapshot sessions for concurrent readers.
class session {
    uint64_t id_;
    std::recursive_mutex lock_;
    static const uint8_t* bytes(std::string_view s) {
        return reinterpret_cast<const uint8_t*>(s.data());
    }
    static uint64_t checked(int64_t n) {
        if (n <= 0) throw error(n);
        return static_cast<uint64_t>(n);
    }
    explicit session(uint64_t id) : id_(id) {}
    uint64_t call(uint64_t op, uint64_t arg=0, std::string_view data={},
                  std::string_view args={}, uint8_t* out=nullptr, size_t cap=0) {
        std::lock_guard<std::recursive_mutex> guard(lock_);
        return checked(vein_v2_call(id_,op,arg,bytes(data),data.size(),
                                     bytes(args),args.size(),out,cap));
    }
    std::string read(uint64_t op, uint64_t arg, std::string_view data={}, std::string_view args={}) {
        std::lock_guard<std::recursive_mutex> guard(lock_);
        auto n = call(op,arg,data,args);
        std::string result(n, '\0');
        auto copied = call(VEIN_COPY,0,{},{},reinterpret_cast<uint8_t*>(result.data()),n);
        if (copied != n) throw error(VEIN_CONFLICT);
        return result;
    }
public:
    session(std::string_view path, std::string_view options)
        : id_(checked(vein_v2_open_with(bytes(path),path.size(),bytes(options),options.size()))) {}
    explicit session(std::string_view path) : id_(checked(vein_v2_open(bytes(path),path.size()))) {}
    session(const session&) = delete;
    session& operator=(const session&) = delete;
    session(session&& other) noexcept : id_(std::exchange(other.id_,0)) {}
    ~session() { if (id_) vein_v2_call(id_,VEIN_CLOSE,0,nullptr,0,nullptr,0,nullptr,0); }
    void close() {
        std::lock_guard<std::recursive_mutex> guard(lock_);
        if (!id_) return;
        auto n = vein_v2_call(id_,VEIN_CLOSE,0,nullptr,0,nullptr,0,nullptr,0);
        if (n != VEIN_LOCKED) id_=0;
        checked(n);
    }
    session snapshot() { return session(call(VEIN_SNAPSHOT)); }
    void reserve_writes(uint64_t size) { call(VEIN_RESERVE_WRITES,size); }
    uint64_t begin_optimistic() { return call(VEIN_TX_BEGIN); }
    std::string optimistic_get(uint64_t token, uint64_t id) {
        return read(VEIN_TX_GET, token, std::to_string(id));
    }
    void optimistic_stage(uint64_t token, std::string_view batch) { call(VEIN_TX_STAGE,token,batch); }
    void optimistic_commit(uint64_t token) { call(VEIN_TX_COMMIT,token); }
    void optimistic_rollback(uint64_t token) { call(VEIN_TX_ROLLBACK,token); }
    void begin() { call(VEIN_BEGIN); }
    void stage(std::string_view batch) { call(VEIN_STAGE,0,batch); }
    void commit() { call(VEIN_COMMIT); }
    void rollback() { call(VEIN_ROLLBACK); }
    std::string get(uint64_t id) { return read(VEIN_GET,id); }
    std::string query(std::string_view sql, std::string_view args="[]") { return read(VEIN_QUERY,0,sql,args); }
    void cursor(std::string_view sql, std::string_view args="[]") { call(VEIN_CURSOR,0,sql,args); }
    std::string next(uint64_t count) { return read(VEIN_NEXT,count); }
    // Workflow replies are JSON. A watch token belongs to this writer.
    std::string storage_stats() { return read(VEIN_STORAGE_STATS,0); }
    std::string maintain() { return read(VEIN_MAINTAIN,0); }
    std::string append_groups(std::string_view request) { return read(VEIN_APPEND_GROUPS,0,request); }
    std::string vector_search(std::string_view request) { return read(VEIN_VECTOR_SEARCH,0,request); }
    std::string lexical_search(std::string_view request) { return read(VEIN_LEXICAL_SEARCH,0,request); }
    std::string head() { return read(VEIN_HEAD,0); }
    std::string name_snapshot(std::string_view name) { return read(VEIN_NAME_SNAPSHOT,0,name); }
    std::string branch(std::string_view name, std::string_view from) {
        return read(VEIN_BRANCH,0,name,from);
    }
    std::string edit_branch(std::string_view name, std::string_view delta, bool cascade=false) {
        return read(VEIN_EDIT_BRANCH,cascade,name,delta);
    }
    std::string diff(std::string_view name) { return read(VEIN_DIFF,0,name); }
    std::string compare(std::string_view name) { return read(VEIN_COMPARE,0,name); }
    std::string merge(std::string_view name) { return read(VEIN_MERGE,0,name); }
    std::string discard(std::string_view name) { return read(VEIN_DISCARD,0,name); }
    std::string hybrid(std::string_view request, std::string_view values) {
        return read(VEIN_HYBRID,0,request,values);
    }
    std::string changes(uint64_t after, uint64_t count) {
        return read(VEIN_CHANGES,after,std::to_string(count));
    }
    // For mode "join", pass a grouped SELECT in request.sql and positional JSON args.
    std::string watch(std::string_view request, std::string_view args="[]") {
        return read(VEIN_WATCH,0,request,args);
    }
    std::string poll(uint64_t token, uint64_t count) {
        return read(VEIN_POLL,token,std::to_string(count));
    }
    std::string unwatch(uint64_t token) { return read(VEIN_UNWATCH,token); }
    std::string remember(std::string_view memory) { return read(VEIN_REMEMBER,0,memory); }
    std::string recall(std::string_view query) { return read(VEIN_RECALL,0,query); }
    std::string retain_from(uint64_t revision) { return read(VEIN_RETAIN,revision); }
    std::string as_of(uint64_t id, uint64_t revision) {
        return read(VEIN_AS_OF,revision,std::to_string(id));
    }
};
}
#endif
