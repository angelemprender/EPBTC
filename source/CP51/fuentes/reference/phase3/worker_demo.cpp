#include "worker_linux.hpp"
#include <iostream>
int main(int argc,char** argv){
    using namespace epb3;
    if(argc!=2){std::cout<<"UNAVAILABLE\n";return 1;}
    Bytes b;char c;
    while(std::cin.get(c)){if(b.size()==MAX_REQUEST){std::cout<<"UNAVAILABLE\n";return 1;}b.push_back(static_cast<uint8_t>(c));}
    if(!std::cin.eof()){std::cout<<"UNAVAILABLE\n";return 1;}
    auto v=InvokeWorker(std::filesystem::path(argv[1]),b);
    std::cout<<Name(v)<<"\n";
    return v==Verdict::Valid?0:v==Verdict::Invalid?2:1;
}
