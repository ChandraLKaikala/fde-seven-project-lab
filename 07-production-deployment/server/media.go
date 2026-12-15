package main

import (
 "context"
 "io"
 "net/http"
 "os"
 "path/filepath"
 "strings"
 "time"
 "go.mongodb.org/mongo-driver/bson"
 "go.mongodb.org/mongo-driver/bson/primitive"
 "go.mongodb.org/mongo-driver/mongo"
 "go.mongodb.org/mongo-driver/mongo/options"
)

type Media struct {
 ID primitive.ObjectID `bson:"_id" json:"id"`
 Title string `bson:"title" json:"title"`
 Type string `bson:"type" json:"type"`
 Size int64 `bson:"size" json:"size"`
}
const maxVideo = 10*1024*1024
func mountMedia(mux *http.ServeMux, col *mongo.Collection, dir string) {
 mux.HandleFunc("GET /api/media",func(w http.ResponseWriter,r *http.Request){
  ctx,c:=context.WithTimeout(r.Context(),5*time.Second);defer c()
  cursor,err:=col.Find(ctx,bson.M{},options.Find().SetLimit(50).SetSort(bson.D{{Key:"_id",Value:-1}}))
  if err!=nil{write(w,500,map[string]string{"error":"media database unavailable"});return};defer cursor.Close(ctx)
  entries:=[]Media{};if cursor.All(ctx,&entries)!=nil{write(w,500,map[string]string{"error":"media database unavailable"});return};write(w,200,entries)
 })
 mux.HandleFunc("POST /api/media",func(w http.ResponseWriter,r *http.Request){
  r.Body=http.MaxBytesReader(w,r.Body,maxVideo+1024*1024)
  if r.ParseMultipartForm(512*1024)!=nil{write(w,400,map[string]string{"error":"upload MP4 or WebM up to 10 MB"});return};defer r.MultipartForm.RemoveAll()
  title:=strings.TrimSpace(r.FormValue("title"));file,header,err:=r.FormFile("file")
  if err!=nil{write(w,400,map[string]string{"error":"video file required"});return};defer file.Close()
  ext:=strings.ToLower(filepath.Ext(header.Filename));typ:="video/mp4";if ext==".webm"{typ="video/webm"}else if ext!=".mp4"{write(w,422,map[string]string{"error":"MP4 or WebM required"});return}
  if len(title)<3||len(title)>150||header.Size<12||header.Size>maxVideo{write(w,422,map[string]string{"error":"title 3–150 bytes; video <=10 MB required"});return}
  first:=make([]byte,12);if _,err=io.ReadFull(file,first);err!=nil{write(w,422,map[string]string{"error":"invalid video"});return}
  if (ext==".mp4"&&string(first[4:8])!="ftyp")||(ext==".webm"&&string(first[:4])!="\x1a\x45\xdf\xa3"){write(w,422,map[string]string{"error":"file header does not match format"});return}
  if _,err=file.Seek(0,io.SeekStart);err!=nil {write(w,500,map[string]string{"error":"unable to read video"});return}
  ctx,c:=context.WithTimeout(r.Context(),8*time.Second);defer c()
  count,err:=col.CountDocuments(ctx,bson.M{});if err!=nil||count>=50{write(w,409,map[string]string{"error":"media catalog limit: 50 videos"});return}
  id:=primitive.NewObjectID();path:=filepath.Join(dir,id.Hex());dst,err:=os.OpenFile(path,os.O_CREATE|os.O_EXCL|os.O_WRONLY,0600)
  if err!=nil{write(w,500,map[string]string{"error":"media storage unavailable"});return}
  size,err:=io.Copy(dst,io.LimitReader(file,maxVideo+1));closeErr:=dst.Close()
  if err!=nil||closeErr!=nil||size>maxVideo{os.Remove(path);write(w,422,map[string]string{"error":"video write failed or file too large"});return}
  entry:=Media{ID:id,Title:title,Type:typ,Size:size}
  if _,err=col.InsertOne(ctx,entry);err!=nil{os.Remove(path);write(w,500,map[string]string{"error":"media database unavailable"});return}
  write(w,201,entry)
 })
 mux.HandleFunc("GET /api/media/{id}/stream",func(w http.ResponseWriter,r *http.Request){
  id,err:=primitive.ObjectIDFromHex(r.PathValue("id"));if err!=nil{write(w,400,map[string]string{"error":"invalid media id"});return}
  ctx,c:=context.WithTimeout(r.Context(),5*time.Second);defer c()
  var media Media;if err=col.FindOne(ctx,bson.M{"_id":id}).Decode(&media);err!=nil{write(w,404,map[string]string{"error":"media not found"});return}
  f,err:=os.Open(filepath.Join(dir,id.Hex()));if err!=nil{write(w,404,map[string]string{"error":"media missing"});return};defer f.Close()
  stat,err:=f.Stat();if err!=nil{write(w,500,map[string]string{"error":"media unavailable"});return}
  w.Header().Set("Content-Type",media.Type);w.Header().Set("X-Content-Type-Options","nosniff");w.Header().Set("Cache-Control","private, no-store")
  http.ServeContent(w,r,id.Hex(),stat.ModTime(),f)
 })
}
