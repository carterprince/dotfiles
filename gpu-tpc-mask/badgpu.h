// Identifies the one faulty GPU, by a hash (64-bit FNV-1a) of its UUID.
#include <glob.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifndef BAD_GPU_HASH
#define BAD_GPU_HASH 0xf6a05e8c475f5d1cull
#endif
#define BAD_TPC 18  // GPC 5, TPC 4 in the kernel log; SMs 36 and 37

enum { GPU_UNKNOWN = -1, GPU_OTHER = 0, GPU_BAD = 1 };

// GPU_UNKNOWN means no driver info is visible (driver not loaded, or a sandbox).
static int find_bad_gpu(void) {
	glob_t g; int r = GPU_UNKNOWN; char buf[4096];
	if (glob("/proc/driver/nvidia/gpus/*/information", 0, NULL, &g)) return r;
	for (size_t i = 0; i < g.gl_pathc && r != GPU_BAD; i++) {
		FILE *f = fopen(g.gl_pathv[i], "r"); if (!f) continue;
		buf[fread(buf, 1, sizeof buf - 1, f)] = 0; fclose(f);
		const char *p = strstr(buf, "GPU-"); if (!p) continue;
		uint64_t h = 0xcbf29ce484222325ull;
		for (; *p && !strchr(" \t\r\n", *p); p++) h = (h ^ (unsigned char)*p) * 0x100000001b3ull;
		r = h == BAD_GPU_HASH ? GPU_BAD : GPU_OTHER;
	}
	globfree(&g); return r;
}
