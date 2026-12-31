package com.readersmix.reels

import com.readersmix.reels.data.GitHubApiClient
import com.readersmix.reels.data.GitHubHttpException
import com.readersmix.reels.model.GitHubSettings
import com.readersmix.reels.model.JobStatus
import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import okio.Buffer
import okio.BufferedSource
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.util.Base64

class GitHubApiContractTest {
    private val settings = GitHubSettings("owner", "repo", "main", "fixture-token")
    private val json = "application/json".toMediaType()
    private fun response(req: Request, code: Int, body: ResponseBody = "{}".toResponseBody(json)) =
        Response.Builder().request(req).protocol(Protocol.HTTP_1_1)
            .code(code).message("fixture").body(body).build()
    private fun api(handler: (Request) -> Response): GitHubApiClient =
        GitHubApiClient(OkHttpClient.Builder().addInterceptor { chain ->
            val req = chain.request()
            assertEquals("Bearer fixture-token", req.header("Authorization"))
            assertEquals("2022-11-28", req.header("X-GitHub-Api-Version"))
            handler(req)
        }.build(), { Base64.getEncoder().encodeToString(it.toByteArray(Charsets.UTF_8)) })

    @Test fun topicDispatchPollReleaseAndDownload() = runBlocking {
        val jid = "rm-fixture"
        val topic = "حركة البندول"
        val seen = mutableListOf<String>()
        val client = api { req ->
            val p = req.url.encodedPath
            seen.add(p)
            when {
                p.endsWith("/dispatches") -> {
                    assertEquals("POST", req.method)
                    val buf = Buffer()
                    req.body!!.writeTo(buf)
                    val payload = JSONObject(buf.readUtf8())
                    assertEquals("main", payload.getString("ref"))
                    val inputs = payload.getJSONObject("inputs")
                    assertEquals(jid, inputs.getString("job_id"))
                    assertEquals("topic", inputs.getString("mode"))
                    assertTrue(inputs.toString().contains(Base64.getEncoder().encodeToString(topic.toByteArray(Charsets.UTF_8))) ||
                               inputs.toString().contains(topic))
                    response(req,204)
                }
                p.endsWith("/runs/42") -> response(req,200,
                    """{"id":42,"display_title":"Reel rm-fixture","status":"completed","conclusion":"success"}""".toResponseBody(json))
                p.endsWith("/releases/tags/job-rm-fixture") -> response(req,200,
                    """{"assets":[{"id":11,"name":"rm-fixture.mp4"},{"id":12,"name":"caption.txt"},{"id":13,"name":"result.json"}]}""".toResponseBody(json))
                p.endsWith("/assets/11") -> {
                    assertEquals("application/octet-stream",req.header("Accept"))
                    response(req,200,byteArrayOf(0,0,0,12,102,116,121,112).toResponseBody())
                }
                p.endsWith("/assets/12") -> response(req,200,"TITLE: عنوان\nCAPTION: شرح\nHASHTAGS: #ReadersMix".toResponseBody())
                else -> error("Unexpected path: $p")
            }
        }
        val dir = kotlin.io.path.createTempDirectory("rm-contract").toFile()
        try {
            assertTrue(client.dispatchTopicRender(settings,jid,topic,"education","short","pro","auto").isSuccess)
            assertEquals(JobStatus.DONE,client.getRun(settings,42).getOrThrow()!!.toJobStatus())
            val assets=client.getReleaseAssets(settings,jid).getOrThrow()!!
            assertEquals(11L,assets.mp4AssetId)
            assertEquals(13L,assets.resultAssetId)
            val dest=File(dir,"video.mp4")
            assertEquals(dest,client.downloadAssetToFile(settings,assets.mp4AssetId!!,dest).getOrThrow())
            assertEquals(8L,dest.length())
            assertTrue(client.downloadAssetAsText(settings,assets.captionAssetId!!).getOrThrow().contains("#ReadersMix"))
            assertEquals(5,seen.size)
        } finally { dir.deleteRecursively() }
    }

    @Test fun authAndMissingReleaseFailures() = runBlocking {
        val auth=api { req -> response(req,401) }
        assertTrue(auth.testConnection(settings).isFailure)
        assertEquals(401,(auth.getRun(settings,42).exceptionOrNull() as GitHubHttpException).code)
        val missing=api { req -> response(req,404) }
        assertNull(missing.getReleaseAssets(settings,"missing").getOrThrow())
    }

    @Test fun truncatedDownloadAndRenameFailurePreservePreviousFile() = runBlocking {
        val dir=kotlin.io.path.createTempDirectory("rm-failure").toFile()
        try {
            val dest=File(dir,"video.mp4").apply { writeText("previous") }
            val short=api { req -> response(req,200,object: ResponseBody() {
                override fun contentType() = null
                override fun contentLength() = 100L
                override fun source(): BufferedSource = Buffer().writeUtf8("short")
            }) }
            assertTrue(short.downloadAssetToFile(settings,11,dest).isFailure)
            assertEquals("previous",dest.readText())
            val normal=api { req -> response(req,200,"new".toResponseBody()) }
            val blocked=File(dir,"blocked").apply { mkdir(); File(this,"child").writeText("keep") }
            assertTrue(normal.downloadAssetToFile(settings,11,blocked).isFailure)
            assertTrue(File(blocked,"child").exists())
            assertTrue(dir.listFiles()!!.none { it.name.endsWith(".part") })
            assertTrue(normal.downloadAssetToFile(settings,11,dest).isSuccess)
            assertEquals("new",dest.readText())
        } finally { dir.deleteRecursively() }
    }
}
