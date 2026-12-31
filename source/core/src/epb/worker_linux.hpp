// Private Linux lab process boundary; no shell, network, FFI or shared native memory.
// One-shot process per transaction (bounded batch), no shared memory.
#pragma once
#include "wire.hpp"
#include <chrono>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <poll.h>
#include <spawn.h>
#include <string>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <array>
namespace epb3 {
enum class Verdict { Valid, Invalid, Unavailable };
inline const char* Name(Verdict v) {
    switch(v) {case Verdict::Valid:return "VALID";case Verdict::Invalid:return "INVALID";default:return "UNAVAILABLE";}
}
struct ScopedFd {
    int fd{-1};
    explicit ScopedFd(int f=-1):fd(f){}
    ~ScopedFd(){ if(fd>=0)close(fd); }
    ScopedFd(const ScopedFd&)=delete;ScopedFd& operator=(const ScopedFd&)=delete;
};
struct ScopedFile {
    FILE* f{nullptr};
    ~ScopedFile(){if(f)fclose(f);}
};
inline Verdict InvokeWorker(const std::filesystem::path& path,const Bytes& data,
                            std::chrono::milliseconds timeout=std::chrono::milliseconds{1000},
                            size_t max_size=MAX_REQUEST) {
    if(!path.is_absolute() || max_size>MAX_BATCH || data.size()>max_size ||
       timeout.count()<1 || timeout.count()>10000) return Verdict::Unavailable;
    // Anonymous temporary file for bounded input avoids pipe-write deadlock/SIGPIPE.
    ScopedFile input{tmpfile()};
    if(!input.f || fchmod(fileno(input.f),0600)!=0 ||
        fwrite(data.data(),1,data.size(),input.f)!=data.size() ||
        fflush(input.f)!=0 || fseek(input.f,0,SEEK_SET)!=0) return Verdict::Unavailable;
    // Ensure the original stdin file descriptor is not inherited after dup2.
    if(fcntl(fileno(input.f),F_SETFD,FD_CLOEXEC)!=0)return Verdict::Unavailable;
    int pipes[2];
    if(pipe2(pipes,O_CLOEXEC)!=0)return Verdict::Unavailable;
    ScopedFd rd{pipes[0]},wr{pipes[1]},nullfd{open("/dev/null",O_WRONLY|O_CLOEXEC)};
    if(nullfd.fd<0 || fcntl(rd.fd,F_SETFL,O_NONBLOCK)!=0)return Verdict::Unavailable;
    // This baseline expects ordinary open standard descriptors.
    if(fileno(input.f)<3 || rd.fd<3 || wr.fd<3 || nullfd.fd<3)return Verdict::Unavailable;
    posix_spawn_file_actions_t actions;
    if(posix_spawn_file_actions_init(&actions)!=0)return Verdict::Unavailable;
    int err=posix_spawn_file_actions_adddup2(&actions,fileno(input.f),STDIN_FILENO);
    if(!err)err=posix_spawn_file_actions_adddup2(&actions,wr.fd,STDOUT_FILENO);
    if(!err)err=posix_spawn_file_actions_adddup2(&actions,nullfd.fd,STDERR_FILENO);
    auto name=path.string();
    std::array<char*,2> argv{name.data(),nullptr};
    // Minimal deterministic environment; no loader override paths or secrets.
    char lang[]="LANG=C";char lc[]="LC_ALL=C";char path_env[]="PATH=/usr/bin:/bin";
    std::array<char*,4> env{lang,lc,path_env,nullptr};
    pid_t pid{};
    if(!err)err=posix_spawn(&pid,name.c_str(),&actions,nullptr,argv.data(),env.data());
    posix_spawn_file_actions_destroy(&actions);
    if(err)return Verdict::Unavailable;
    close(wr.fd);wr.fd=-1;
    const auto deadline=std::chrono::steady_clock::now()+timeout;
    std::string reply;bool eof=false,reaped=false,failed=false;
    int status=0;
    while(!reaped || !eof){
        if(std::chrono::steady_clock::now()>=deadline){failed=true;break;}
        if(!reaped){
            auto w=waitpid(pid,&status,WNOHANG);
            if(w==pid)reaped=true;
            else if(w<0 && errno!=EINTR){reaped=true;failed=true;break;}
        }
        if(!eof){
            std::array<char,32> b{};
            auto n=read(rd.fd,b.data(),b.size());
            if(n>0){reply.append(b.data(),static_cast<size_t>(n));if(reply.size()>16){failed=true;break;}}
            else if(n==0)eof=true;
            else if(errno!=EAGAIN && errno!=EINTR){failed=true;break;}
        }
        if(reaped && eof)break;
        auto left=std::chrono::duration_cast<std::chrono::milliseconds>(deadline-std::chrono::steady_clock::now()).count();
        if(left<=0){failed=true;break;}
        pollfd pfd{eof?-1:rd.fd,POLLIN|POLLHUP,0};
        // Poll in short intervals to reap child after output closes.
        if(poll(&pfd,1,static_cast<int>(left<10?left:10))<0 && errno!=EINTR){failed=true;break;}
    }
    if(!reaped){
        // Only the locally spawned process. Never consider a failure to run a consensus rejection.
        kill(pid,SIGKILL);
        while(waitpid(pid,&status,0)<0 && errno==EINTR){}
    }
    if(failed || !reaped || !WIFEXITED(status))return Verdict::Unavailable;
    if(WEXITSTATUS(status)==0 && reply=="VALID\n")return Verdict::Valid;
    if(WEXITSTATUS(status)==2 && reply=="INVALID\n")return Verdict::Invalid;
    return Verdict::Unavailable;
}
}
