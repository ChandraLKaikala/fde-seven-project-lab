package main

import (
 "context"
 "encoding/json"
 "log"
 "net/http"
 "os"
 "strings"
 "time"
 "go.mongodb.org/mongo-driver/bson"
 "go.mongodb.org/mongo-driver/bson/primitive"
 "go.mongodb.org/mongo-driver/mongo"
 "go.mongodb.org/mongo-driver/mongo/options"
 "go.mongodb.org/mongo-driver/mongo/readpref"
)

type Task struct { ID primitive.ObjectID `bson:"_id,omitempty" json:"id"`; Title string `bson:"title" json:"title"`; Done bool `bson:"done" json:"done"` }
func write(w http.ResponseWriter, code int,v any){w.Header().Set("Content-Type","application/json");w.WriteHeader(code);json.NewEncoder(w).Encode(v)}
func main(){
 uri:=os.Getenv("MONGO_URI");if uri==""{uri="mongodb://localhost:27017"}
 ctx,cancel:=context.WithTimeout(context.Background(),10*time.Second);defer cancel()
 client,err:=mongo.Connect(ctx,options.Client().ApplyURI(uri));if err!=nil{log.Fatal(err)};defer client.Disconnect(context.Background())
 if err=client.Ping(ctx,readpref.Primary());err!=nil{log.Fatal(err)}
 col:=client.Database("fde_lab").Collection("tasks")
 mux:=http.NewServeMux()
 mediaDir:=os.Getenv("MEDIA_DIR");if mediaDir==""{mediaDir="./media"};if err:=os.MkdirAll(mediaDir,0700);err!=nil{log.Fatal(err)}
 mountMedia(mux,client.Database("fde_lab").Collection("media"),mediaDir)
 mux.HandleFunc("GET /health",func(w http.ResponseWriter,r *http.Request){ctx,c:=context.WithTimeout(r.Context(),2*time.Second);defer c();if client.Ping(ctx,readpref.Primary())!=nil{write(w,503,map[string]string{"status":"unavailable"});return};write(w,200,map[string]string{"status":"ok"})})
 mux.HandleFunc("GET /api/activity", func(w http.ResponseWriter, r *http.Request) {
    ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
    defer cancel()
    count, err := col.CountDocuments(ctx, bson.M{"done": false})
    w.Header().Set("Cache-Control", "no-store")
    if err != nil {
        write(w, 503, map[string]string{"error": "activity unavailable"})
        return
    }
    write(w, 200, map[string]int64{"count": count})
 })
 mux.HandleFunc("GET /api/tasks",func(w http.ResponseWriter,r *http.Request){ctx,c:=context.WithTimeout(r.Context(),5*time.Second);defer c();cur,e:=col.Find(ctx,bson.M{},options.Find().SetLimit(100));if e!=nil{write(w,500,map[string]string{"error":"database"});return};defer cur.Close(ctx);items:=[]Task{};if e=cur.All(ctx,&items);e!=nil{write(w,500,map[string]string{"error":"database"});return};write(w,200,items)})
 mux.HandleFunc("POST /api/tasks",func(w http.ResponseWriter,r *http.Request){r.Body=http.MaxBytesReader(w,r.Body,8192);var t Task;if json.NewDecoder(r.Body).Decode(&t)!=nil||strings.TrimSpace(t.Title)==""||len(t.Title)>200{write(w,400,map[string]string{"error":"title required, max 200"});return};t.ID=primitive.NewObjectID();t.Done=false;ctx,c:=context.WithTimeout(r.Context(),5*time.Second);defer c();if _,e:=col.InsertOne(ctx,t);e!=nil{write(w,500,map[string]string{"error":"database"});return};write(w,201,t)})
 mux.HandleFunc("PATCH /api/tasks/{id}",func(w http.ResponseWriter,r *http.Request){id,e:=primitive.ObjectIDFromHex(r.PathValue("id"));if e!=nil{write(w,400,map[string]string{"error":"invalid id"});return};ctx,c:=context.WithTimeout(r.Context(),5*time.Second);defer c();res,e:=col.UpdateOne(ctx,bson.M{"_id":id},bson.M{"$set":bson.M{"done":true}});if e!=nil{write(w,500,map[string]string{"error":"database"});return};if res.MatchedCount==0{write(w,404,map[string]string{"error":"not found"});return};write(w,200,map[string]bool{"done":true})})
 s:=&http.Server{Addr:":8080",Handler:mux,ReadHeaderTimeout:5*time.Second,ReadTimeout:10*time.Second,WriteTimeout:15*time.Second};log.Fatal(s.ListenAndServe())
}
