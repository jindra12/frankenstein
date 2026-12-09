#include <hip/hip_runtime.h>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

static uint64_t available_ram() {
    std::ifstream input("/proc/meminfo"); std::string line;
    while (std::getline(input, line)) {
        std::istringstream stream(line); std::string key; uint64_t value;
        if (stream >> key >> value && key == "MemAvailable:") return value * 1024;
    }
    return 0;
}
__global__ void fill(uint64_t *p, uint64_t count) {
    for (uint64_t i = blockIdx.x * uint64_t(blockDim.x) + threadIdx.x;
         i < count; i += gridDim.x * uint64_t(blockDim.x)) p[i] = UINT64_C(0x1234abcddeadbeef) ^ i;
}
int main(int argc, char **argv) {
    if (argc != 3) { std::cerr << "Usage: hip-allocation device|host|managed BYTES\n"; return 2; }
    const std::string kind = argv[1]; const uint64_t bytes = std::stoull(argv[2]);
    if (bytes == 0 || bytes % 8 || available_ram() < bytes + UINT64_C(20536870912)) {
        std::cerr << "Allocation refused by the 20GB RAM reserve plus 512MiB transient margin\n"; return 3;
    }
    uint64_t *device = nullptr; void *host = nullptr;
    const auto start = std::chrono::steady_clock::now(); hipError_t error;
    if (kind == "device") error = hipMalloc(&device, bytes);
    else if (kind == "managed") error = hipMallocManaged(&device, bytes, hipMemAttachGlobal);
    else if (kind == "host") {
        error = hipHostMalloc(&host, bytes, hipHostMallocMapped);
        if (error == hipSuccess) error = hipHostGetDevicePointer(reinterpret_cast<void **>(&device), host, 0);
    } else return 2;
    if (error != hipSuccess) { std::cerr << hipGetErrorString(error) << '\n'; return 4; }
    const auto allocated = std::chrono::steady_clock::now();
    hipLaunchKernelGGL(fill, dim3(4096), dim3(256), 0, 0, device, bytes / 8);
    error = hipGetLastError(); if (error == hipSuccess) error = hipDeviceSynchronize();
    const auto filled = std::chrono::steady_clock::now();
    bool verified = error == hipSuccess;
    for (const uint64_t index : {UINT64_C(0), bytes / 16, bytes / 8 - 1}) {
        uint64_t value = 0;
        if (hipMemcpy(&value, device + index, sizeof(value), hipMemcpyDeviceToHost) != hipSuccess ||
            value != (UINT64_C(0x1234abcddeadbeef) ^ index)) verified = false;
    }
    const uint64_t available = available_ram();
    if (kind == "host") error = hipHostFree(host); else error = hipFree(device);
    const double alloc_seconds = std::chrono::duration<double>(allocated-start).count();
    const double write_seconds = std::chrono::duration<double>(filled-allocated).count();
    std::cout << "{\"kind\":\"" << kind << "\",\"bytes\":" << bytes
              << ",\"allocation_seconds\":" << alloc_seconds << ",\"gpu_write_seconds\":" << write_seconds
              << ",\"gpu_write_GB_per_second\":" << bytes / write_seconds / 1e9
              << ",\"available_ram_after_touch\":" << available
              << ",\"verified\":" << (verified ? "true" : "false") << "}\n";
    return verified && error == hipSuccess && available >= UINT64_C(20000000000) ? 0 : 5;
}
