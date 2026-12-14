export type Lang='zh'|'en'
export type Row={label:string,value:number,group?:string,x?:number,y?:number,start?:number,end?:number,ids?:string[],[key:string]:any}
export type GraphNode={id:string,label:string,value:number,group?:string,year?:number,ids?:string[],[key:string]:any}
export type Edge={source:string,target:string,value:number,ids?:string[],[key:string]:any}
export type Panel={id:string,title:string,title_en:string,method:string,method_en:string,kind:string,rows?:Row[],nodes?:GraphNode[],edges?:Edge[],directed?:boolean,coverage?:number}
export type Analysis={sections:Record<string,Panel[]>,metrics:Record<string,number|string|null>,assignments:Record<string,string>,query:Record<string,any>}
export type Work={id:string,title:string,publication_year:number,abstract:string,doi:string,cited_by_count:number,authors:string[],source:string, [key:string]:any}
