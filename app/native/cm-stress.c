/* cm-stress: Computer Manager's own stability tests, instead of stress-ng, memtester and glmark2.
 *
 *   cm-stress cpu SECONDS [THREADS]   every core at full load (wide floating point + integer work); every
 *                                     result is checked, so a wrong answer under load is found, not just a crash
 *   cm-stress mem MB                  memtester's tests on MB of memory (locked in RAM when run as root)
 *   cm-stress gpu SECONDS [--nvidia]  a heavy shader drawn off screen; each frame read back must equal the first
 *   cm-stress gpu-info [--nvidia]     the renderer's name only (draws nothing)
 *
 * Output is one line per event: STATUS ..., ERROR ..., RENDERER ..., PROGRESS <percent> <test>, RESULT ...
 * Exit: 0 all right, 1 errors found, 2 the test couldn't start (no memory, no graphics), 3 the graphics driver failed.
 * No libraries beyond libc: EGL and OpenGL ES are opened with dlopen, so it builds without their headers.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stop_now;
static void on_signal(int s) { (void)s; stop_now = 1; }

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

#define BARRIER() __asm__ volatile("" ::: "memory")

/* ------------------------------------------------------------------ processor */

#define N 96                      /* three 96x96 double matrices: 216 KB, stays in each core's L2 */
#define IBUF (1u << 17)           /* 1 MB of 64-bit words for the integer part */
#define PRIMES_BELOW 200000
#define PRIME_COUNT 17984         /* known answer */

__attribute__((target_clones("arch=x86-64-v3", "default")))
static uint64_t matmul(const double *a, const double *b, double *c) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) c[i * N + j] = 0;
    for (int i = 0; i < N; i++)
        for (int k = 0; k < N; k++) {
            double x = a[i * N + k];
            for (int j = 0; j < N; j++) c[i * N + j] += x * b[k * N + j];
        }
    uint64_t h = 0;
    for (int i = 0; i < N * N; i++) {
        uint64_t bits;
        memcpy(&bits, &c[i], 8);
        h = (h ^ bits) * 0x100000001b3ULL;
    }
    return h;
}

__attribute__((target_clones("arch=x86-64-v3", "default")))
static uint64_t mix(uint64_t *buf, uint64_t seed) {
    for (unsigned i = 0; i < IBUF; i++) buf[i] = seed = seed * 6364136223846793005ULL + 1442695040888963407ULL;
    uint64_t h = 0;
    for (int r = 0; r < 4; r++)
        for (unsigned i = 0; i < IBUF; i++) {
            uint64_t x = buf[i] ^ (buf[(i * 7 + r) & (IBUF - 1)] >> 29);
            x *= 0x9E3779B97F4A7C15ULL;
            buf[i] = x ^ (x >> 31);
            h += buf[i] ^ (h << 7);
        }
    return h;
}

static int count_primes(unsigned char *sieve) {
    memset(sieve, 1, PRIMES_BELOW);
    sieve[0] = sieve[1] = 0;
    for (int i = 2; (long)i * i < PRIMES_BELOW; i++)
        if (sieve[i])
            for (int j = i * i; j < PRIMES_BELOW; j += i) sieve[j] = 0;
    int n = 0;
    for (int i = 0; i < PRIMES_BELOW; i++) n += sieve[i];
    return n;
}

static double A[N * N], B[N * N];
static uint64_t ref_mat, ref_mix;
static double deadline;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static unsigned long total_rounds, total_errors;

static void *cpu_worker(void *arg) {
    int id = (int)(long)arg;
    double *c = aligned_alloc(64, sizeof(double) * N * N);
    uint64_t *buf = aligned_alloc(64, sizeof(uint64_t) * IBUF);
    unsigned char *sieve = malloc(PRIMES_BELOW);
    if (!c || !buf || !sieve) {
        printf("ERROR thread=%d no memory\n", id);
        pthread_mutex_lock(&lock); total_errors++; pthread_mutex_unlock(&lock);
        return NULL;
    }
    unsigned long rounds = 0, errors = 0;
    while (!stop_now && now() < deadline) {
        for (int k = 0; k < 8; k++)
            if (matmul(A, B, c) != ref_mat) { errors++; printf("ERROR thread=%d test=floating-point round=%lu\n", id, rounds); }
        if (mix(buf, 12345) != ref_mix) { errors++; printf("ERROR thread=%d test=integer round=%lu\n", id, rounds); }
        if (count_primes(sieve) != PRIME_COUNT) { errors++; printf("ERROR thread=%d test=primes round=%lu\n", id, rounds); }
        rounds++;
        if (errors) fflush(stdout);
        if (errors > 50) break;       /* enough to know */
    }
    pthread_mutex_lock(&lock);
    total_rounds += rounds;
    total_errors += errors;
    pthread_mutex_unlock(&lock);
    free(c); free(buf); free(sieve);
    return NULL;
}

static int cmd_cpu(int seconds, int threads) {
    if (threads <= 0) threads = (int)sysconf(_SC_NPROCESSORS_ONLN);
    if (threads <= 0) threads = 1;
    uint64_t s = 42;
    for (int i = 0; i < N * N; i++) {
        s = s * 6364136223846793005ULL + 1;
        A[i] = (double)(s >> 11) / 9007199254740992.0 - 0.5;
        s = s * 6364136223846793005ULL + 1;
        B[i] = (double)(s >> 11) / 9007199254740992.0 - 0.5;
    }
    /* the answers every thread must keep getting: worked out twice, before the load starts */
    double *c = malloc(sizeof(double) * N * N);
    uint64_t *buf = malloc(sizeof(uint64_t) * IBUF);
    unsigned char *sieve = malloc(PRIMES_BELOW);
    if (!c || !buf || !sieve) { puts("RESULT no memory"); return 2; }
    ref_mat = matmul(A, B, c);
    ref_mix = mix(buf, 12345);
    if (matmul(A, B, c) != ref_mat || mix(buf, 12345) != ref_mix || count_primes(sieve) != PRIME_COUNT) {
        puts("ERROR the processor gave different answers before the load started");
        puts("RESULT errors=1");
        return 1;
    }
    free(c); free(buf); free(sieve);

    printf("STATUS threads=%d seconds=%d\n", threads, seconds);
    fflush(stdout);
    double start = now();
    deadline = start + seconds;
    pthread_t *t = calloc(threads, sizeof *t);
    for (int i = 0; i < threads; i++) pthread_create(&t[i], NULL, cpu_worker, (void *)(long)i);
    while (!stop_now && now() < deadline) {
        sleep(1);
        int left = (int)(deadline - now());
        static int said = -1;
        if (left % 10 == 0 && left != said) { printf("STATUS left=%d\n", left); fflush(stdout); said = left; }
    }
    stop_now = 1;
    for (int i = 0; i < threads; i++) pthread_join(t[i], NULL);
    printf("STATUS rounds=%lu seconds=%.0f\n", total_rounds, now() - start);
    if (total_errors) { printf("RESULT errors=%lu\n", total_errors); return 1; }
    printf("RESULT ok rounds=%lu\n", total_rounds);
    return 0;
}

/* ------------------------------------------------------------------ memory (memtester's tests) */

typedef uint64_t ul;
#define ONE 1ULL
#define UL_BITS 64
static unsigned long mem_errors;

static int report(const char *test, size_t i, ul a, ul b) {
    mem_errors++;
    if (mem_errors <= 20)
        printf("FAILURE %s: 0x%016llx != 0x%016llx at offset 0x%zx\n", test, (unsigned long long)a, (unsigned long long)b, i * sizeof(ul));
    return 1;
}

static int compare(const char *test, volatile ul *a, volatile ul *b, size_t n) {
    int bad = 0;
    BARRIER();
    for (size_t i = 0; i < n; i++)
        if (a[i] != b[i]) bad |= report(test, i, a[i], b[i]);
    return bad;
}

static ul rnd(void) {
    static ul s = 0x2545F4914F6CDD1DULL;
    s ^= s << 13; s ^= s >> 7; s ^= s << 17;
    return s;
}

static int t_stuck_address(volatile ul *buf, size_t count) {
    int bad = 0;
    for (int j = 0; j < 16; j++) {
        for (size_t i = 0; i < count; i++) buf[i] = ((j + i) % 2) == 0 ? (ul)(uintptr_t)&buf[i] : ~(ul)(uintptr_t)&buf[i];
        BARRIER();
        for (size_t i = 0; i < count; i++) {
            ul want = ((j + i) % 2) == 0 ? (ul)(uintptr_t)&buf[i] : ~(ul)(uintptr_t)&buf[i];
            if (buf[i] != want) bad |= report("stuck address", i, buf[i], want);
        }
        if (stop_now) break;
    }
    return bad;
}

typedef void (*op_fn)(volatile ul *, volatile ul *, size_t, ul);
static void op_random(volatile ul *a, volatile ul *b, size_t n, ul q) { (void)q; for (size_t i = 0; i < n; i++) a[i] = b[i] = rnd(); }
static void op_xor(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) { a[i] ^= q; b[i] ^= q; } }
static void op_sub(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) { a[i] -= q; b[i] -= q; } }
static void op_mul(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) { a[i] *= q; b[i] *= q; } }
static void op_div(volatile ul *a, volatile ul *b, size_t n, ul q) { if (!q) q = 1; for (size_t i = 0; i < n; i++) { a[i] /= q; b[i] /= q; } }
static void op_or(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) { a[i] |= q; b[i] |= q; } }
static void op_and(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) { a[i] &= q; b[i] &= q; } }
static void op_seqinc(volatile ul *a, volatile ul *b, size_t n, ul q) { for (size_t i = 0; i < n; i++) a[i] = b[i] = i + q; }

static int t_op(const char *name, op_fn f, volatile ul *a, volatile ul *b, size_t n) {
    f(a, b, n, rnd());
    return compare(name, a, b, n);
}

static int t_pattern(const char *name, int rounds, ul (*pat)(int, size_t), volatile ul *a, volatile ul *b, size_t n) {
    int bad = 0;
    for (int j = 0; j < rounds && !stop_now; j++) {
        for (size_t i = 0; i < n; i++) a[i] = b[i] = pat(j, i);
        bad |= compare(name, a, b, n);
    }
    return bad;
}
static ul p_solid(int j, size_t i) { (void)i; return (j % 2) ? 0 : ~0ULL; }
static ul p_checker(int j, size_t i) { (void)i; return (j % 2) ? 0x5555555555555555ULL : 0xaaaaaaaaaaaaaaaaULL; }
static ul p_block(int j, size_t i) { (void)i; ul b = (ul)(j * 16 % 256); return b * 0x0101010101010101ULL; }
static ul p_walk1(int j, size_t i) { (void)i; int k = j % (2 * UL_BITS); return ONE << (k < UL_BITS ? k : 2 * UL_BITS - k - 1); }
static ul p_walk0(int j, size_t i) { return ~p_walk1(j, i); }
static ul p_spread(int j, size_t i) { int k = j % (2 * UL_BITS); k = k < UL_BITS ? k : 2 * UL_BITS - k - 1;
                                      ul v = (ONE << k) | (ONE << ((k + 2) % UL_BITS)); return (i % 2) ? ~v : v; }
static ul p_flip(int j, size_t i) { ul v = ONE << (j % UL_BITS); return (i % 2) ? ~v : v; }

static int t_narrow(volatile ul *a, volatile ul *b, size_t n, int width) {
    /* fill through 8- or 16-bit writes, then compare as 64-bit words */
    for (size_t i = 0; i < n; i++) {
        ul v = rnd();
        if (width == 8) {
            volatile uint8_t *pa = (volatile uint8_t *)&a[i], *pb = (volatile uint8_t *)&b[i];
            for (int k = 0; k < 8; k++) { pa[k] = (uint8_t)(v >> (8 * k)); pb[k] = (uint8_t)(v >> (8 * k)); }
        } else {
            volatile uint16_t *pa = (volatile uint16_t *)&a[i], *pb = (volatile uint16_t *)&b[i];
            for (int k = 0; k < 4; k++) { pa[k] = (uint16_t)(v >> (16 * k)); pb[k] = (uint16_t)(v >> (16 * k)); }
        }
    }
    return compare(width == 8 ? "8-bit writes" : "16-bit writes", a, b, n);
}

static int cmd_mem(long mb) {
    if (mb <= 0) { puts("RESULT nothing to test"); return 2; }
    size_t bytes = (size_t)mb << 20;
    volatile ul *buf = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_POPULATE, -1, 0);
    while (buf == MAP_FAILED && mb > 64) {   /* like memtester: take what's there */
        mb -= mb / 8;
        bytes = (size_t)mb << 20;
        buf = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_POPULATE, -1, 0);
    }
    if (buf == MAP_FAILED) { puts("RESULT couldn't get the memory"); return 2; }
    int locked = mlock((void *)buf, bytes) == 0;
    printf("STATUS megabytes=%ld locked=%s\n", mb, locked ? "yes" : "no");
    size_t n = bytes / sizeof(ul) / 2;
    volatile ul *a = buf, *b = buf + n;

    struct { const char *name; int kind; op_fn f; ul (*pat)(int, size_t); int rounds; } tests[] = {
        {"Stuck Address", 0, NULL, NULL, 0},
        {"Random Value", 1, op_random, NULL, 0}, {"Compare XOR", 1, op_xor, NULL, 0}, {"Compare SUB", 1, op_sub, NULL, 0},
        {"Compare MUL", 1, op_mul, NULL, 0}, {"Compare DIV", 1, op_div, NULL, 0}, {"Compare OR", 1, op_or, NULL, 0},
        {"Compare AND", 1, op_and, NULL, 0}, {"Sequential Increment", 1, op_seqinc, NULL, 0},
        {"Solid Bits", 2, NULL, p_solid, 16}, {"Block Sequential", 2, NULL, p_block, 16}, {"Checkerboard", 2, NULL, p_checker, 16},
        {"Bit Spread", 2, NULL, p_spread, 16}, {"Bit Flip", 2, NULL, p_flip, 16}, {"Walking Ones", 2, NULL, p_walk1, 16},
        {"Walking Zeroes", 2, NULL, p_walk0, 16}, {"8-bit Writes", 3, NULL, NULL, 8}, {"16-bit Writes", 3, NULL, NULL, 16},
    };
    int count = sizeof tests / sizeof tests[0];
    /* the random value test fills both halves the same; the compare tests after it work on that */
    for (int t = 0; t < count && !stop_now; t++) {
        printf("PROGRESS %d %s\n", t * 100 / count, tests[t].name);
        fflush(stdout);
        double t0 = now();
        int bad;
        switch (tests[t].kind) {
            case 0: bad = t_stuck_address(buf, n * 2); break;
            case 1: bad = t_op(tests[t].name, tests[t].f, a, b, n); break;
            case 2: bad = t_pattern(tests[t].name, tests[t].rounds, tests[t].pat, a, b, n); break;
            default: bad = t_narrow(a, b, n, tests[t].rounds); break;
        }
        printf("  %-20s: %s (%.0f s)\n", tests[t].name, bad ? "FAILED" : "ok", now() - t0);
        fflush(stdout);
    }
    munmap((void *)buf, bytes);
    if (stop_now && !mem_errors) { puts("RESULT stopped"); return 0; }
    printf("PROGRESS 100 done\n");
    if (mem_errors) { printf("RESULT errors=%lu\n", mem_errors); return 1; }
    puts("RESULT ok");
    return 0;
}

/* ------------------------------------------------------------------ graphics (EGL + OpenGL ES 2, through dlopen) */

typedef void *EGLDisplay, *EGLContext, *EGLSurface, *EGLConfig, *EGLDeviceEXT;
typedef int32_t EGLint;
typedef unsigned EGLBoolean, EGLenum;
typedef unsigned GLuint, GLenum, GLbitfield;
typedef int GLint, GLsizei;
typedef float GLfloat;
typedef unsigned char GLubyte;

#define EGL_NONE 0x3038
#define EGL_VENDOR 0x3053
#define EGL_EXTENSIONS 0x3055
#define EGL_PLATFORM_DEVICE_EXT 0x313F
#define EGL_DRM_DEVICE_FILE_EXT 0x3233
#define EGL_OPENGL_ES_API 0x30A0
#define EGL_CONTEXT_CLIENT_VERSION 0x3098
#define EGL_RENDERABLE_TYPE 0x3040
#define EGL_OPENGL_ES2_BIT 0x0004
#define EGL_SURFACE_TYPE 0x3033
#define EGL_PBUFFER_BIT 0x0001
#define EGL_RED_SIZE 0x3024
#define EGL_GREEN_SIZE 0x3023
#define EGL_BLUE_SIZE 0x3022
#define EGL_WIDTH 0x3057
#define EGL_HEIGHT 0x3056

#define GL_VENDOR 0x1F00
#define GL_RENDERER 0x1F01
#define GL_VERSION 0x1F02
#define GL_FRAGMENT_SHADER 0x8B30
#define GL_VERTEX_SHADER 0x8B31
#define GL_COMPILE_STATUS 0x8B81
#define GL_LINK_STATUS 0x8B82
#define GL_FRAMEBUFFER 0x8D40
#define GL_COLOR_ATTACHMENT0 0x8CE0
#define GL_FRAMEBUFFER_COMPLETE 0x8CD5
#define GL_TEXTURE_2D 0x0DE1
#define GL_RGBA 0x1908
#define GL_UNSIGNED_BYTE 0x1401
#define GL_TEXTURE_MIN_FILTER 0x2801
#define GL_TEXTURE_MAG_FILTER 0x2800
#define GL_NEAREST 0x2600
#define GL_ARRAY_BUFFER 0x8892
#define GL_STATIC_DRAW 0x88E4
#define GL_FLOAT 0x1406
#define GL_TRIANGLE_STRIP 0x0005
#define GL_NO_ERROR 0

static struct {
    void *(*GetProcAddress)(const char *);
    EGLDisplay (*GetDisplay)(void *);
    EGLDisplay (*GetPlatformDisplayEXT)(EGLenum, void *, const EGLint *);
    EGLBoolean (*QueryDevicesEXT)(EGLint, EGLDeviceEXT *, EGLint *);
    const char *(*QueryDeviceStringEXT)(EGLDeviceEXT, EGLint);
    EGLBoolean (*Initialize)(EGLDisplay, EGLint *, EGLint *);
    EGLBoolean (*Terminate)(EGLDisplay);
    const char *(*QueryString)(EGLDisplay, EGLint);
    EGLBoolean (*BindAPI)(EGLenum);
    EGLBoolean (*ChooseConfig)(EGLDisplay, const EGLint *, EGLConfig *, EGLint, EGLint *);
    EGLContext (*CreateContext)(EGLDisplay, EGLConfig, EGLContext, const EGLint *);
    EGLSurface (*CreatePbufferSurface)(EGLDisplay, EGLConfig, const EGLint *);
    EGLBoolean (*MakeCurrent)(EGLDisplay, EGLSurface, EGLSurface, EGLContext);
} egl;

static struct {
    const GLubyte *(*GetString)(GLenum);
    GLenum (*GetError)(void);
    GLuint (*CreateShader)(GLenum);
    void (*ShaderSource)(GLuint, GLsizei, const char *const *, const GLint *);
    void (*CompileShader)(GLuint);
    void (*GetShaderiv)(GLuint, GLenum, GLint *);
    void (*GetShaderInfoLog)(GLuint, GLsizei, GLsizei *, char *);
    GLuint (*CreateProgram)(void);
    void (*AttachShader)(GLuint, GLuint);
    void (*BindAttribLocation)(GLuint, GLuint, const char *);
    void (*LinkProgram)(GLuint);
    void (*GetProgramiv)(GLuint, GLenum, GLint *);
    void (*UseProgram)(GLuint);
    GLint (*GetUniformLocation)(GLuint, const char *);
    void (*Uniform2f)(GLint, GLfloat, GLfloat);
    void (*GenTextures)(GLsizei, GLuint *);
    void (*BindTexture)(GLenum, GLuint);
    void (*TexImage2D)(GLenum, GLint, GLint, GLsizei, GLsizei, GLint, GLenum, GLenum, const void *);
    void (*TexParameteri)(GLenum, GLenum, GLint);
    void (*GenFramebuffers)(GLsizei, GLuint *);
    void (*BindFramebuffer)(GLenum, GLuint);
    void (*FramebufferTexture2D)(GLenum, GLenum, GLenum, GLuint, GLint);
    GLenum (*CheckFramebufferStatus)(GLenum);
    void (*GenBuffers)(GLsizei, GLuint *);
    void (*BindBuffer)(GLenum, GLuint);
    void (*BufferData)(GLenum, long, const void *, GLenum);
    void (*VertexAttribPointer)(GLuint, GLint, GLenum, unsigned char, GLsizei, const void *);
    void (*EnableVertexAttribArray)(GLuint);
    void (*Viewport)(GLint, GLint, GLsizei, GLsizei);
    void (*DrawArrays)(GLenum, GLint, GLsizei);
    void (*Finish)(void);
    void (*ReadPixels)(GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, void *);
    GLenum (*GetGraphicsResetStatusEXT)(void);
} gl;

static void *glib, *elib;
static void *sym(const char *name) {
    void *p = glib ? dlsym(glib, name) : NULL;
    if (!p && egl.GetProcAddress) p = egl.GetProcAddress(name);
    return p;
}

static int load_egl(void) {
    elib = dlopen("libEGL.so.1", RTLD_NOW | RTLD_LOCAL);
    if (!elib) return 0;
    egl.GetProcAddress = dlsym(elib, "eglGetProcAddress");
#define E(f, n) egl.f = dlsym(elib, n); if (!egl.f) return 0;
    E(GetDisplay, "eglGetDisplay") E(Initialize, "eglInitialize") E(Terminate, "eglTerminate") E(QueryString, "eglQueryString")
    E(BindAPI, "eglBindAPI") E(ChooseConfig, "eglChooseConfig") E(CreateContext, "eglCreateContext")
    E(CreatePbufferSurface, "eglCreatePbufferSurface") E(MakeCurrent, "eglMakeCurrent")
#undef E
    if (egl.GetProcAddress) {
        egl.GetPlatformDisplayEXT = egl.GetProcAddress("eglGetPlatformDisplayEXT");
        egl.QueryDevicesEXT = egl.GetProcAddress("eglQueryDevicesEXT");
        egl.QueryDeviceStringEXT = egl.GetProcAddress("eglQueryDeviceStringEXT");
    }
    return 1;
}

static int load_gl(void) {
    glib = dlopen("libGLESv2.so.2", RTLD_NOW | RTLD_LOCAL);
#define G(f, n) gl.f = sym(n); if (!gl.f) { fprintf(stderr, "missing %s\n", n); return 0; }
    G(GetString, "glGetString") G(GetError, "glGetError") G(CreateShader, "glCreateShader") G(ShaderSource, "glShaderSource")
    G(CompileShader, "glCompileShader") G(GetShaderiv, "glGetShaderiv") G(GetShaderInfoLog, "glGetShaderInfoLog")
    G(CreateProgram, "glCreateProgram") G(AttachShader, "glAttachShader") G(BindAttribLocation, "glBindAttribLocation")
    G(LinkProgram, "glLinkProgram") G(GetProgramiv, "glGetProgramiv") G(UseProgram, "glUseProgram")
    G(GetUniformLocation, "glGetUniformLocation") G(Uniform2f, "glUniform2f") G(GenTextures, "glGenTextures")
    G(BindTexture, "glBindTexture") G(TexImage2D, "glTexImage2D") G(TexParameteri, "glTexParameteri")
    G(GenFramebuffers, "glGenFramebuffers") G(BindFramebuffer, "glBindFramebuffer") G(FramebufferTexture2D, "glFramebufferTexture2D")
    G(CheckFramebufferStatus, "glCheckFramebufferStatus") G(GenBuffers, "glGenBuffers") G(BindBuffer, "glBindBuffer")
    G(BufferData, "glBufferData") G(VertexAttribPointer, "glVertexAttribPointer") G(EnableVertexAttribArray, "glEnableVertexAttribArray")
    G(Viewport, "glViewport") G(DrawArrays, "glDrawArrays") G(Finish, "glFinish") G(ReadPixels, "glReadPixels")
#undef G
    gl.GetGraphicsResetStatusEXT = sym("glGetGraphicsResetStatusEXT");
    return 1;
}

/* PCI vendor of a /dev/dri node, read from sysfs (never from the card itself, so a sleeping RTX stays asleep) */
static unsigned drm_vendor(const char *node) {
    const char *base = strrchr(node, '/');
    char path[256];
    snprintf(path, sizeof path, "/sys/class/drm/%s/device/vendor", base ? base + 1 : node);
    FILE *f = fopen(path, "r");
    unsigned v = 0;
    if (f) { if (fscanf(f, "%x", &v) != 1) v = 0; fclose(f); }
    return v;
}

/* The display to draw on: with --nvidia the NVIDIA card's; otherwise a card that isn't NVIDIA's, so the RTX isn't woken */
static EGLDisplay pick_display(int nvidia) {
    if (egl.QueryDevicesEXT && egl.QueryDeviceStringEXT && egl.GetPlatformDisplayEXT) {
        EGLDeviceEXT devs[16];
        EGLint n = 0;
        if (egl.QueryDevicesEXT(16, devs, &n)) {
            EGLDeviceEXT software = NULL;
            for (int i = 0; i < n; i++) {
                const char *node = egl.QueryDeviceStringEXT(devs[i], EGL_DRM_DEVICE_FILE_EXT);
                if (!node) { if (!software) software = devs[i]; continue; }
                unsigned v = drm_vendor(node);
                if ((nvidia && v == 0x10de) || (!nvidia && v && v != 0x10de))
                    return egl.GetPlatformDisplayEXT(EGL_PLATFORM_DEVICE_EXT, devs[i], NULL);
            }
            if (nvidia) return NULL;
            if (software) return egl.GetPlatformDisplayEXT(EGL_PLATFORM_DEVICE_EXT, software, NULL);
        }
    }
    return nvidia ? NULL : egl.GetDisplay(NULL);
}

static const char *VS =
    "attribute vec2 pos;\n"
    "void main() { gl_Position = vec4(pos, 0.0, 1.0); }\n";
/* a Julia set with colors from cos(): pure arithmetic, so every frame comes out exactly the same */
static const char *FS =
    "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n"
    "uniform vec2 res;\n"
    "void main() {\n"
    "  vec2 z = gl_FragCoord.xy / res * 3.0 - 1.5;\n"
    "  vec3 c = vec3(0.0);\n"
    "  for (int i = 0; i < 192; i++) {\n"
    "    float f = float(i);\n"
    "    z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + vec2(-0.8 + 0.1 * sin(f * 0.05), 0.156);\n"
    "    z = clamp(z, -4.0, 4.0);\n"
    "    c += 0.5 + 0.5 * cos(vec3(z.x, z.y, z.x * z.y) + f * 0.1);\n"
    "  }\n"
    "  gl_FragColor = vec4(fract(c / 192.0 * 7.0), 1.0);\n"
    "}\n";

static GLuint shader(GLenum type, const char *src) {
    GLuint s = gl.CreateShader(type);
    gl.ShaderSource(s, 1, &src, NULL);
    gl.CompileShader(s);
    GLint ok = 0;
    gl.GetShaderiv(s, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[512] = "";
        gl.GetShaderInfoLog(s, sizeof log, NULL, log);
        printf("ERROR shader: %s\n", log);
        return 0;
    }
    return s;
}

static uint64_t fnv(const unsigned char *p, size_t n) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) h = (h ^ p[i]) * 1099511628211ULL;
    return h;
}

static int cmd_gpu(int seconds, int nvidia, int info_only) {
    if (!load_egl()) { puts("RESULT no EGL library (libEGL.so.1)"); return 2; }
    EGLDisplay dpy = pick_display(nvidia);
    EGLint major, minor;
    if (!dpy || !egl.Initialize(dpy, &major, &minor)) {
        puts(nvidia ? "RESULT the NVIDIA card has no EGL display" : "RESULT no EGL display");
        return 2;
    }
    egl.BindAPI(EGL_OPENGL_ES_API);
    const EGLint cfg_attr[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
                               EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE};
    const EGLint cfg_any[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_NONE};
    EGLConfig cfg = NULL;
    EGLint got = 0;
    if (!egl.ChooseConfig(dpy, cfg_attr, &cfg, 1, &got) || !got) {
        got = 0;
        egl.ChooseConfig(dpy, cfg_any, &cfg, 1, &got);   /* surfaceless displays may offer no pbuffer configs */
    }
    const EGLint ctx_attr[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
    EGLContext ctx = egl.CreateContext(dpy, got ? cfg : NULL, NULL, ctx_attr);
    if (!ctx) { puts("RESULT couldn't create an OpenGL ES context"); return 2; }
    EGLSurface surf = NULL;
    if (got) {
        const EGLint pb[] = {EGL_WIDTH, 16, EGL_HEIGHT, 16, EGL_NONE};
        surf = egl.CreatePbufferSurface(dpy, cfg, pb);
    }
    if (!egl.MakeCurrent(dpy, surf, surf, ctx) && !(surf && egl.MakeCurrent(dpy, NULL, NULL, ctx))) {
        puts("RESULT couldn't start drawing");
        return 2;
    }
    if (!load_gl()) { puts("RESULT no OpenGL ES library"); return 2; }
    printf("RENDERER %s\n", (const char *)gl.GetString(GL_RENDERER));
    printf("STATUS vendor=%s version=%s\n", (const char *)gl.GetString(GL_VENDOR), (const char *)gl.GetString(GL_VERSION));
    fflush(stdout);
    if (info_only) { egl.Terminate(dpy); return 0; }

    const int W = 1920, H = 1080;
    GLuint tex, fbo, vbo;
    gl.GenTextures(1, &tex);
    gl.BindTexture(GL_TEXTURE_2D, tex);
    gl.TexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    gl.TexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    gl.TexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    gl.GenFramebuffers(1, &fbo);
    gl.BindFramebuffer(GL_FRAMEBUFFER, fbo);
    gl.FramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
    if (gl.CheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) { puts("RESULT couldn't make a 1920x1080 picture"); return 2; }

    GLuint vs = shader(GL_VERTEX_SHADER, VS), fs = shader(GL_FRAGMENT_SHADER, FS);
    if (!vs || !fs) { puts("RESULT the test shader doesn't compile"); return 3; }
    GLuint prog = gl.CreateProgram();
    gl.AttachShader(prog, vs);
    gl.AttachShader(prog, fs);
    gl.BindAttribLocation(prog, 0, "pos");
    gl.LinkProgram(prog);
    GLint linked = 0;
    gl.GetProgramiv(prog, GL_LINK_STATUS, &linked);
    if (!linked) { puts("RESULT the test shader doesn't link"); return 3; }
    gl.UseProgram(prog);
    gl.Uniform2f(gl.GetUniformLocation(prog, "res"), (GLfloat)W, (GLfloat)H);
    static const GLfloat quad[] = {-1, -1, 1, -1, -1, 1, 1, 1};
    gl.GenBuffers(1, &vbo);
    gl.BindBuffer(GL_ARRAY_BUFFER, vbo);
    gl.BufferData(GL_ARRAY_BUFFER, sizeof quad, quad, GL_STATIC_DRAW);
    gl.VertexAttribPointer(0, 2, GL_FLOAT, 0, 0, NULL);
    gl.EnableVertexAttribArray(0);
    gl.Viewport(0, 0, W, H);

    unsigned char *pixels = malloc((size_t)W * H * 4);
    if (!pixels) { puts("RESULT no memory"); return 2; }
    gl.DrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    gl.ReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
    uint64_t want = fnv(pixels, (size_t)W * H * 4);
    if (gl.GetError() != GL_NO_ERROR) { puts("RESULT the driver reported an error on the first frame"); return 3; }

    double start = now(), end = start + seconds, last_check = start, last_status = start;
    unsigned long frames = 1, wrong = 0, checks = 0;
    int batch = 1;
    while (!stop_now && now() < end) {
        double t0 = now();
        for (int i = 0; i < batch; i++) gl.DrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        gl.Finish();
        frames += batch;
        double took = now() - t0;
        if (took < 0.2 && batch < 4096) batch *= 2;        /* aim at about a quarter second per batch */
        else if (took > 0.5 && batch > 1) batch /= 2;
        if (gl.GetGraphicsResetStatusEXT && gl.GetGraphicsResetStatusEXT() != 0) {
            puts("ERROR the graphics driver reset the card");
            printf("RESULT driver reset after %lu frames\n", frames);
            return 3;
        }
        if (now() - last_check >= 3) {          /* read the picture back: it must not have changed by a single bit */
            gl.ReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
            checks++;
            if (fnv(pixels, (size_t)W * H * 4) != want) {
                wrong++;
                printf("ERROR frame %lu came out different\n", frames);
            }
            GLenum e = gl.GetError();
            if (e != GL_NO_ERROR) { printf("ERROR OpenGL error 0x%x\n", e); printf("RESULT driver error after %lu frames\n", frames); return 3; }
            last_check = now();
        }
        if (now() - last_status >= 5) {
            printf("STATUS frames=%lu fps=%.1f\n", frames, frames / (now() - start));
            fflush(stdout);
            last_status = now();
        }
    }
    printf("STATUS frames=%lu fps=%.1f checked=%lu\n", frames, frames / (now() - start), checks);
    if (wrong) { printf("RESULT errors=%lu\n", wrong); return 1; }
    printf("RESULT ok frames=%lu\n", frames);
    return 0;
}

int main(int argc, char **argv) {
    signal(SIGTERM, on_signal);
    signal(SIGINT, on_signal);
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (argc >= 3 && !strcmp(argv[1], "cpu")) return cmd_cpu(atoi(argv[2]), argc > 3 ? atoi(argv[3]) : 0);
    if (argc >= 3 && !strcmp(argv[1], "mem")) return cmd_mem(atol(argv[2]));
    if (argc >= 3 && !strcmp(argv[1], "gpu")) return cmd_gpu(atoi(argv[2]), argc > 3 && !strcmp(argv[3], "--nvidia"), 0);
    if (argc >= 2 && !strcmp(argv[1], "gpu-info")) return cmd_gpu(0, argc > 2 && !strcmp(argv[2], "--nvidia"), 1);
    fprintf(stderr, "usage: cm-stress cpu SECONDS [THREADS] | mem MB | gpu SECONDS [--nvidia] | gpu-info [--nvidia]\n");
    return 2;
}
