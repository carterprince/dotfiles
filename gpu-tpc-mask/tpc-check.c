// Checks that CUDA work stays off the faulty GPU unit, by asking a test kernel which SMs it ran on.
// Exit: 0 fine or not applicable, 1 faulty unit in use, 2 check failed. --notify: desktop notification when not fine.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

#include "badgpu.h"

#define N 4096
static int notify;

static void finish(int code, const char *title, const char *body) {
	printf("%s%s%s\n", title, *body ? ": " : "", body); fflush(stdout);
	if (notify && *body) { if (fork()) wait(NULL); else { execlp("notify-send", "notify-send", "-u", code ? "critical" : "normal", title, body, (char *)NULL); _exit(0); } }  // wait, or systemd kills it when we exit
	exit(code);
}

// Each block stays busy for a while, so that blocks spread over every available SM.
static const char ptx[] =
	".version 7.1\n.target sm_86\n.address_size 64\n"
	".visible .entry where(.param .u64 out) {\n"
	".reg .u32 %r<5>; .reg .u64 %d<4>; .reg .f32 %f<2>; .reg .pred %p<2>;\n"
	"ld.param.u64 %d0, [out]; cvta.to.global.u64 %d1, %d0;\n"
	"mov.u32 %r0, %smid; mov.u32 %r1, %ctaid.x; mul.wide.u32 %d2, %r1, 4; add.u64 %d3, %d1, %d2;\n"
	"mov.u32 %r2, 0; mov.f32 %f0, 0f3F800000;\n"
	"L: mul.f32 %f0, %f0, 0f3F800347; add.u32 %r2, %r2, 1; setp.lt.u32 %p0, %r2, 20000; @%p0 bra L;\n"
	"setp.gt.f32 %p1, %f0, 0f00000000; @!%p1 bra E; st.global.u32 [%d3], %r0;\n"
	"E: ret; }\n";

int main(int argc, char **argv) {
	notify = argc > 1 && !strcmp(argv[1], "--notify");
	int gpu = find_bad_gpu();
	if (gpu == GPU_UNKNOWN) finish(0, "No NVIDIA driver loaded, nothing to check", "");
	if (gpu == GPU_OTHER) finish(0, "GPU fix no longer needed", "The faulty GPU is gone. To remove the fix, run ~/.local/src/dotfiles/gpu-tpc-mask/install.sh");

	void *so = dlopen("libcuda.so.1", RTLD_NOW);
	if (!so) finish(2, "GPU fix could not be checked", "libcuda.so.1 not found");
#define CALL(name, types, ...) do { \
		int (*fn) types = (int (*) types)dlsym(so, #name); int e = fn ? fn(__VA_ARGS__) : -1; \
		if (e) { char m[128]; snprintf(m, sizeof m, "%s returned %d. Details: journalctl --user -u tpc-check", #name, e); finish(2, "GPU fix could not be checked", m); } \
	} while (0)
	int dev; void *ctx, *mod, *f, *st, *g, *gx; uint64_t buf; static uint32_t sm[N];
	CALL(cuInit, (unsigned), 0);
	CALL(cuDeviceGet, (int *, int), &dev, 0);
	CALL(cuDevicePrimaryCtxRetain, (void **, int), &ctx, dev);
	CALL(cuCtxSetCurrent, (void *), ctx);
	CALL(cuModuleLoadData, (void **, const void *), &mod, ptx);
	CALL(cuModuleGetFunction, (void **, void *, const char *), &f, mod, "where");
	CALL(cuMemAlloc_v2, (uint64_t *, size_t), &buf, sizeof sm);
	CALL(cuStreamCreate, (void **, unsigned), &st, 0);
	void *args[] = {&buf};
#define LAUNCH() CALL(cuLaunchKernel, (void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **, void **), f, N, 1, 1, 256, 1, 1, 0, st, args, NULL)
	int bad = 0;
	for (int pass = 0; pass < 2; pass++) {  // CUDA graphs prepare launches differently, so check both ways
		CALL(cuMemsetD32_v2, (uint64_t, unsigned, size_t), buf, 0xffffffffu, N);
		if (pass == 0) LAUNCH();
		else {
			CALL(cuStreamBeginCapture_v2, (void *, int), st, 0);
			LAUNCH();
			CALL(cuStreamEndCapture, (void *, void **), st, &g);
			CALL(cuGraphInstantiateWithFlags, (void **, void *, unsigned long long), &gx, g, 0);
			CALL(cuGraphLaunch, (void *, void *), gx, st);
		}
		CALL(cuStreamSynchronize, (void *), st);
		CALL(cuMemcpyDtoH_v2, (void *, uint64_t, size_t), sm, buf, sizeof sm);
		int used = 0, hit = 0; char seen[1024] = {0};
		for (int i = 0; i < N; i++) {
			if (sm[i] >= sizeof seen) finish(2, "GPU fix could not be checked", "the test kernel gave bad results");
			if (!seen[sm[i]]) { seen[sm[i]] = 1; used++; hit |= sm[i] / 2 == BAD_TPC; }
		}
		printf("%s: %d SMs in use, faulty unit %s\n", pass ? "CUDA graph" : "normal launch", used, hit ? "IN USE" : "off");
		if (used < 60) finish(2, "GPU fix could not be checked", "the test did not reach enough of the GPU");
		bad |= hit;
	}
	if (bad) finish(1, "GPU fix is not working", "The faulty unit is in use, so CUDA results could be wrong. Details: journalctl --user -u tpc-check");
	finish(0, "GPU fix is working", "" );
}
