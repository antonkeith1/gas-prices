// Picks every US street address out of the OpenStreetMap planet file in one pass. curl ... | ./pick coords.bin > addresses.tsv
#include <osmium/io/pbf_input.hpp>
#include <osmium/handler.hpp>
#include <osmium/visitor.hpp>
#include <cstdio>
#include <vector>
#include <string>
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
static bool us(double y,double x){return (y>24.4&&y<49.4&&x>-125&&x<-66.9)||(y>51&&y<71.5&&x<-129.9)||(y>18.9&&y<22.3&&x>-160.3&&x<-154.7);}
struct Pick: osmium::handler::Handler{
  std::vector<uint64_t> bits=std::vector<uint64_t>((15ULL<<30)/64,0); std::vector<uint64_t> rank; FILE*co; uint64_t kept=0,seen=0,out=0,ways=0; const int32_t*at=nullptr;
  Pick(const char*f){co=fopen(f,"wb");setvbuf(co,nullptr,_IOFBF,1<<24);}
  static std::string clean(const char*s){std::string r=s?s:"";for(char&c:r)if(c=='\t'||c=='\n'||c=='\r')c=' ';return r;}
  void put(const osmium::TagList&t,double y,double x){const char*n=t["addr:housenumber"],*s=t["addr:street"];if(!n||!s)return;const char*c=t["addr:country"];if(c&&std::string(c)!="US")return;
    printf("%.5f\t%.5f\t%s\t%s\t%s\t%s\t%s\n",y,x,clean(n).c_str(),clean(s).c_str(),clean(t["addr:city"]).c_str(),clean(t["addr:postcode"]).c_str(),clean(t["addr:state"]).c_str());++out;}
  void node(const osmium::Node&n){if(++seen%1000000000==0)fprintf(stderr,"nodes %lu kept %lu out %lu\n",seen,kept,out);if(!n.location().valid())return;double y=n.location().lat_without_check(),x=n.location().lon_without_check();if(!us(y,x))return;
    uint64_t id=n.id();if(id/64>=bits.size())return;bits[id/64]|=1ULL<<(id%64);int32_t p[2]={n.location().y(),n.location().x()};fwrite(p,4,2,co);++kept;if(!n.tags().empty())put(n.tags(),y,x);}
  void index(){fclose(co);rank.resize(bits.size()/8+1);uint64_t r=0;for(size_t i=0;i<bits.size();++i){if(i%8==0)rank[i/8]=r;r+=__builtin_popcountll(bits[i]);}
    int f=open("coords.bin",O_RDONLY);at=(const int32_t*)mmap(nullptr,kept*8,PROT_READ,MAP_SHARED,f,0);fprintf(stderr,"index done %lu\n",kept);}
  void way(const osmium::Way&w){if(!at)index();if(++ways%200000000==0)fprintf(stderr,"ways %lu out %lu\n",ways,out);if(w.tags().empty()||!w.tags()["addr:housenumber"]||w.nodes().empty())return;uint64_t id=w.nodes()[0].ref();
    if(id/64>=bits.size()||!(bits[id/64]>>(id%64)&1))return;uint64_t r=rank[id/512];for(uint64_t i=id/512*8;i<id/64;++i)r+=__builtin_popcountll(bits[i]);r+=__builtin_popcountll(bits[id/64]&((1ULL<<(id%64))-1));put(w.tags(),at[r*2]/1e7,at[r*2+1]/1e7);}
};
int main(int,char**a){osmium::io::File f("-","pbf");osmium::io::Reader r(f,osmium::osm_entity_bits::node|osmium::osm_entity_bits::way);Pick p(a[1]);osmium::apply(r,p);r.close();fprintf(stderr,"end nodes %lu ways %lu addresses %lu\n",p.seen,p.ways,p.out);}
