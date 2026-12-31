// CP22: call the exact native helper used on both consensus retarget paths.
#include <pow.cpp>
#include <iostream>
#include <string>
int main() {
    std::string hex;
    uint64_t elapsed, span;
    const auto limit = UintToArith256(uint256{"7fffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"});
    while (std::cin >> hex >> elapsed >> span) {
        const auto target = UintToArith256(uint256::FromHex(hex).value());
        std::cout << EPBExactRetarget(target, elapsed, span, limit).GetHex() << '\n';
    }
}
