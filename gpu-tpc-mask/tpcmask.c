// Keeps CUDA work off a faulty TPC. Loaded by the CUDA driver through CUDA_INJECTION64_PATH.
// Technique and driver offsets from libsmctrl (J. Bakita, UNC): http://rtsrv.cs.unc.edu/cgit/cgit.cgi/libsmctrl.git
//
// Only acts on the GPU identified in badgpu.h; any other GPU is left alone.
// GPU_TPC_MASK=off disables this for one program (e.g. for a profiler); =verbose prints a launch count at exit.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "badgpu.h"

#define BAD_TPCS (1ull << BAD_TPC)

static uint64_t launches;
static void report(void) { fprintf(stderr, "tpcmask: kept %lu launches off the faulty unit\n", (unsigned long)launches); }

static void die(const char *why) {
	fprintf(stderr, "tpcmask: could not turn off the faulty GPU unit (%s). Stopping, since results could be wrong.\n"
	                "tpcmask: to run anyway, set GPU_TPC_MASK=off. Source: ~/.local/src/dotfiles/gpu-tpc-mask\n", why);
	_exit(86);
}

// Runs just before each kernel's launch descriptor (QMD) goes to the GPU.
static void on_launch(void *u, int domain, int cbid, const void *params) {
	(void)u; (void)domain; (void)cbid;
	__atomic_fetch_add(&launches, 1, __ATOMIC_RELAXED);
	if (*(const uint32_t *)params < 5 * sizeof(void *)) die("unexpected callback layout, driver changed?");
	char *qmd = ((char *const *)params)[4];
	if (!qmd) die("no launch descriptor, driver changed?");
	uint8_t ver = *(uint8_t *)(qmd + 72);
	if (ver < 0x16 || ver >= 0x40) die("unexpected launch descriptor version, driver changed?");
	*(uint32_t *)(qmd + 84) |= (uint32_t)BAD_TPCS;          // set bit = TPC disabled
	*(uint32_t *)(qmd + 88) |= (uint32_t)(BAD_TPCS >> 32);
}

__attribute__((visibility("default"))) int InitializeInjection(void) {
	static int done; if (__atomic_exchange_n(&done, 1, __ATOMIC_SEQ_CST)) return 1;
	const char *e = getenv("GPU_TPC_MASK");
	if (e && !strcmp(e, "off")) return 1;
	if (find_bad_gpu() == GPU_OTHER) return 1;  // when unsure, mask: it only costs 2 of 82 SMs
	static const unsigned char id[16] = {0x2c, 0x8e, 0x0a, 0xd8, 0x07, 0x10, 0xab, 0x4e, 0x90, 0xdd, 0x54, 0x71, 0x9f, 0xe5, 0xf7, 0x4b};
	void *cuda = dlopen("libcuda.so.1", RTLD_LAZY | RTLD_NOLOAD);
	int (*get)(const void **, const void *) = cuda ? (int (*)(const void **, const void *))dlsym(cuda, "cuGetExportTable") : NULL;
	if (!get) die("libcuda not found");
	const uintptr_t *t = NULL;
	if (get((const void **)&t, id) || !t || t[0] < 7 * sizeof(void *)) die("driver callback table missing");
	int (*subscribe)(uint32_t *, void (*)(void *, int, int, const void *), void *) = (void *)t[3];
	int (*enable)(uint32_t, uint32_t, int, int) = (void *)t[6];
	uint32_t h;
	if (subscribe(&h, on_launch, NULL)) die("driver refused the callback; is a profiler attached?");
	if (enable(1, h, 0xb, 0x1)) die("driver refused to enable the callback");
	if (e && !strcmp(e, "verbose")) atexit(report);
	return 1;
}
