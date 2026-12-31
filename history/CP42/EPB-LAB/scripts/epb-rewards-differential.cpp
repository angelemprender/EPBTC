// Native calculation against the actual candidate header; offline and not a node.
#include <epb/lab_rewards.h>
#include <iostream>
int main() {
    int height;
    while (std::cin >> height) {
        auto r = epb::Rewards(height);
        std::cout << height << ' ' << r.miner << ' ' << r.creator << ' '
                  << r.custodian << ' ' << r.initial << ' ' << r.Total() << '\n';
    }
    return std::cin.eof() ? 0 : 2;
}
