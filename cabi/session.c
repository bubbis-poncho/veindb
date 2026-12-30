// One worker owns one linear Blood handle. No Blood values or caller buffers
// survive a synchronous request. IDs are monotonic, never pointer addresses.
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

extern int64_t vein_v2_worker(void);
typedef struct session {
    struct session *next;
    pthread_t thread;
    pthread_cond_t cv;
    uint64_t id, op, arg;
    const uint8_t *input[2];
    size_t sizes[2];
    uint8_t *result;
    size_t length;
    int64_t status;
    int busy, pending, dead;
} Session;

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static Session *sessions;
static uint64_t sequence;
static _Thread_local Session *current;

static Session **slot(uint64_t id) {
    Session **p=&sessions;
    while (*p && (*p)->id!=id) p=&(*p)->next;
    return p;
}

static void *run(void *arg) {
    Session *s = current = arg;
    int64_t status = vein_v2_worker();
    pthread_mutex_lock(&lock);
    s->dead=1;
    s->pending=0;
    s->status=status;
    pthread_cond_signal(&s->cv);
    pthread_mutex_unlock(&lock);
    current=NULL;
    return NULL;
}

uint64_t vein_link_wait(void) {
    Session *s=current;
    if (!s) return 0;
    pthread_mutex_lock(&lock);
    while (!s->pending) pthread_cond_wait(&s->cv,&lock);
    uint64_t op=s->op;
    pthread_mutex_unlock(&lock);
    return op;
}
uint64_t vein_link_arg(void) { return current->arg; }
uint64_t vein_link_size(uint64_t i) { return current->sizes[i]; }
void vein_link_copy(uint64_t i, uint8_t *out, size_t n) {
    if (n && n==current->sizes[i]) memcpy(out,current->input[i],n);
}

uint64_t vein_link_reply(int64_t status, const uint8_t *data, size_t n) {
    Session *s=current;
    uint8_t *copy=NULL;
    uint64_t accepted=1;
    if (n) {
        if (n>(128u<<20) || !(copy=malloc(n))) { status=-12; n=0; accepted=0; }
        else memcpy(copy,data,n);
    }
    pthread_mutex_lock(&lock);
    s->result=copy;
    s->length=n;
    s->status=status;
    s->input[0]=s->input[1]=NULL;
    s->pending=0;
    pthread_cond_signal(&s->cv);
    pthread_mutex_unlock(&lock);
    return accepted;
}

static void dispose(Session *s) {
    *slot(s->id)=s->next;
    pthread_mutex_unlock(&lock);
    pthread_join(s->thread,NULL);
    pthread_cond_destroy(&s->cv);
    free(s->result);
    free(s);
}

int64_t vein_link_start(const uint8_t *data, size_t n, uint64_t op) {
    if (!n || n>(128u<<20) || (op!=1 && op!=2 && op!=41)) return -1;
    Session *s=calloc(1,sizeof *s);
    if (!s) return -12;
    if (pthread_cond_init(&s->cv,NULL)) { free(s); return -14; }
    pthread_mutex_lock(&lock);
    s->op=op;
    s->input[0]=data;
    s->sizes[0]=n;
    s->pending=s->busy=1;
    if (sequence==INT64_MAX || pthread_create(&s->thread,NULL,run,s)) {
        pthread_mutex_unlock(&lock);
        pthread_cond_destroy(&s->cv);
        free(s);
        return -14;
    }
    s->id=++sequence;
    s->next=sessions;
    sessions=s;
    while (s->pending) pthread_cond_wait(&s->cv,&lock);
    if (s->dead) {
        int64_t result=s->status;
        dispose(s);
        return result;
    }
    s->busy=0;
    int64_t result=(int64_t)s->id;
    pthread_mutex_unlock(&lock);
    return result;
}

// Enter with the registry locked. Reserve the handle while copying, so a
// large result cannot stall other sessions or be freed during the copy.
static void deliver(Session *s, uint8_t *out, size_t capacity) {
    if (s->length && s->length<=capacity) {
        s->busy=1;
        pthread_mutex_unlock(&lock);
        memcpy(out,s->result,s->length);
        free(s->result);
        pthread_mutex_lock(&lock);
        s->result=NULL;
        s->length=0;
    }
    s->busy=0;
    pthread_mutex_unlock(&lock);
}

int64_t vein_link_call(uint64_t id, uint64_t op, uint64_t arg, const uint8_t *input,
    size_t n, const uint8_t *args, size_t m, uint8_t *out, size_t capacity) {
    if (op<3 || op>40 || n>(64u<<20) || m>(8u<<20)) return -1;
    pthread_mutex_lock(&lock);
    Session *s=*slot(id);
    if (!s || s->busy) { int status=s ? -8 : -1; pthread_mutex_unlock(&lock); return status; }
    if (op==13) {
        int64_t len=s->length ? (int64_t)s->length : -1;
        deliver(s,out,capacity);
        return len;
    }
    if (s->dead) {
        if (op==3) dispose(s);
        else pthread_mutex_unlock(&lock);
        return -11;
    }
    free(s->result);
    s->result=NULL;
    s->length=0;
    s->op=op; s->arg=arg;
    s->input[0]=input; s->sizes[0]=n;
    s->input[1]=args; s->sizes[1]=m;
    s->pending=s->busy=1;
    pthread_cond_signal(&s->cv);
    while (s->pending) pthread_cond_wait(&s->cv,&lock);
    int64_t status=s->status;
    if (op==3) {
        dispose(s);
        return status;
    }
    deliver(s,out,capacity);
    return status;
}
