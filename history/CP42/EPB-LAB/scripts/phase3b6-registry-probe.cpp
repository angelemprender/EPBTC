// Private regtest registry conformance probe (actual candidate header).
#include <epb/wire.hpp>
#include <iostream>
int main() {
    using namespace epb3;
    for(uint32_t h=0;h<=280;++h){
        for(uint8_t id:{uint8_t{0},uint8_t{1},uint8_t{2},uint8_t{3},uint8_t{4},uint8_t{255}}){
            Bytes p(35,0);p[0]=0x52;p[1]=0x21;p[2]=id;
            std::cout<<h<<','<<unsigned(id)<<','<<CreationAllowed(p,h)<<'\n';
        }
    }
    for(unsigned id=0;id<=255;++id){
        Bytes p(35,0);p[0]=0x52;p[1]=0x21;p[2]=static_cast<uint8_t>(id);
        std::cout<<"300,"<<id<<','<<CreationAllowed(p,300)<<'\n';
    }
    for(const auto& s:SUITES)std::cout<<"size,"<<unsigned(s.id)<<','<<s.pk<<','<<s.sig<<'\n';
    for(uint32_t h=1;h<=280;++h)std::cerr<<h<<','<<CreationPolicyChanges(h-1,h)<<'\n';
}
