#include <hip/hip_runtime.h>
#include <cstdio>

__global__ void oracle_fill(int *output) { output[threadIdx.x] = threadIdx.x * 7; }
int main() {
    int *device = nullptr;
    int host[256] = {};
    hipDeviceProp_t properties{};
    if (hipGetDeviceProperties(&properties, 0) != hipSuccess) return 1;
    if (hipMalloc(&device, sizeof(host)) != hipSuccess) return 2;
    hipLaunchKernelGGL(oracle_fill, dim3(1), dim3(256), 0, 0, device);
    if (hipGetLastError() != hipSuccess || hipDeviceSynchronize() != hipSuccess) return 3;
    if (hipMemcpy(host, device, sizeof(host), hipMemcpyDeviceToHost) != hipSuccess) return 4;
    if (hipFree(device) != hipSuccess) return 5;
    for (int i = 0; i < 256; ++i) if (host[i] != i * 7) return 6;
    std::printf("HIP kernel verified: %s (%s)\n", properties.name, properties.gcnArchName);
}
